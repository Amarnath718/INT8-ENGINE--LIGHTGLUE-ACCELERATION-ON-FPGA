"""Faster driver for the mm_tile engine on the PYNQ-Z2.

Differences from tile_driver.py: whole matrices are packed into tile layout ONCE
into shared (CMA) buffers; per tile the driver only writes the three buffer addresses
(plus start) and polls. Weights can be packed once and reused with pack().

    eng = FastTileEngine('mm_tile.bit')
    Wp  = eng.pack(W)            # weights [out][in], once
    C   = eng.matmul_nt(x, Wp)   # x[M][K] int8, returns int32 [M][out]  (= x @ W.T)
"""
import time
import numpy as np

T = 64
CTRL, A_ADDR, BT_ADDR, C_ADDR, KT = 0x00, 0x10, 0x1c, 0x28, 0x34   # from the synthesis report


class Packed:
    def __init__(self, buf, rows, k, rb, chunks):
        self.buf, self.R, self.K, self.rb, self.chunks = buf, rows, k, rb, chunks


class FastTileEngine:
    def __init__(self, bitfile=None, ip_name="mm_tile_0", max_kt=8, ip=None, alloc=None):
        if ip is None:                                   # real board
            from pynq import Overlay, allocate
            self.ol = Overlay(bitfile)
            ip = getattr(self.ol, ip_name)
            def alloc(shape, dtype):
                # cacheable buffers make CPU reads/writes fast; we flush/invalidate explicitly
                try:
                    return allocate(shape=shape, dtype=dtype, cacheable=True)
                except TypeError:
                    return allocate(shape=shape, dtype=dtype)
        self.ip, self.alloc, self.max_kt, self._cbuf = ip, alloc, max_kt, None
        arr = getattr(getattr(ip, 'mmio', None), 'array', None)   # uint32 view of the AXI-Lite registers
        self._arr = arr
        for off in (A_ADDR, BT_ADDR, C_ADDR):            # 64-bit address pairs: clear upper words
            ip.write(off + 4, 0)

    def pack(self, X):
        """int8 [R][K] -> shared buffer, layout [chunk][rowblock][kt][64][64]."""
        X = np.ascontiguousarray(X, dtype=np.int8)
        R, K = X.shape
        Rp, Kp = -(-R // T) * T, -(-K // T) * T
        rb = Rp // T
        Xp = np.zeros((Rp, Kp), np.int8)
        Xp[:R, :K] = X
        chunks, parts, off = [], [], 0
        for k0 in range(0, Kp, self.max_kt * T):
            kt = min(self.max_kt, (Kp - k0) // T)
            sub = Xp[:, k0:k0 + kt * T].reshape(rb, T, kt, T).transpose(0, 2, 1, 3)
            flat = np.ascontiguousarray(sub).reshape(-1)
            parts.append(flat)
            chunks.append((kt, off))
            off += flat.size
        buf = self.alloc((off,), np.int8)
        buf[:] = np.concatenate(parts)
        buf.flush()
        return Packed(buf, R, K, rb, chunks)

    def matmul_nt(self, A, Bt):
        """C = A @ Bt.T ; A:[M][K], Bt:[N][K] (arrays or Packed). Returns int32 [M][N]."""
        t0 = time.perf_counter()
        Ap = A if isinstance(A, Packed) else self.pack(A)
        Bp = Bt if isinstance(Bt, Packed) else self.pack(Bt)
        t1 = time.perf_counter()
        assert Ap.K == Bp.K and [c[0] for c in Ap.chunks] == [c[0] for c in Bp.chunks], "inner dimensions must match"
        nch, Mb, Nb = len(Ap.chunks), Ap.rb, Bp.rb
        need = nch * Mb * Nb * T * T
        if self._cbuf is None or self._cbuf.size < need:
            self._cbuf = self.alloc((need,), np.int32)
        cbuf = self._cbuf
        a0, b0, c0 = Ap.buf.physical_address, Bp.buf.physical_address, cbuf.physical_address
        ip, last_kt, n = self.ip, -1, 0
        arr = self._arr
        if arr is not None:                                  # fast path: direct register array
            for (kt, aoff), (_, boff) in zip(Ap.chunks, Bp.chunks):
                arr[KT >> 2] = kt
                tb = kt * T * T
                for i in range(Mb):
                    arr[A_ADDR >> 2] = a0 + aoff + i * tb
                    for j in range(Nb):
                        arr[BT_ADDR >> 2] = b0 + boff + j * tb
                        arr[C_ADDR >> 2] = c0 + n * T * T * 4
                        arr[CTRL >> 2] = 1                   # ap_start
                        while (arr[CTRL >> 2] & 0x4) == 0:   # wait for ap_idle
                            pass
                        n += 1
            t2 = time.perf_counter()
            cbuf.invalidate()
            t3 = time.perf_counter()
            C = np.array(cbuf[:need]).reshape(nch, Mb, Nb, T, T)
            C = C[0] if nch == 1 else C.sum(axis=0)          # skip the extra pass when K fits one chunk
            out = C.transpose(0, 2, 1, 3).reshape(Mb * T, Nb * T)[:Ap.R, :Bp.R]
            t4 = time.perf_counter()
            self.last = {"pack_ms": (t1 - t0) * 1e3, "tiles_ms": (t2 - t1) * 1e3,
                         "invalidate_ms": (t3 - t2) * 1e3, "unpack_ms": (t4 - t3) * 1e3,
                         "tiles": n}
            return out
        for (kt, aoff), (_, boff) in zip(Ap.chunks, Bp.chunks):
            if kt != last_kt:
                ip.write(KT, kt)
                last_kt = kt
            tb = kt * T * T                                  # bytes per tile pair
            for i in range(Mb):
                ip.write(A_ADDR, a0 + aoff + i * tb)
                for j in range(Nb):
                    ip.write(BT_ADDR, b0 + boff + j * tb)
                    ip.write(C_ADDR, c0 + n * T * T * 4)
                    ip.write(CTRL, 1)                        # ap_start
                    while (ip.read(CTRL) & 0x4) == 0:        # wait for ap_idle
                        pass
                    n += 1
        cbuf.invalidate()
        C = np.array(cbuf[:need]).reshape(nch, Mb, Nb, T, T).sum(axis=0)
        return C.transpose(0, 2, 1, 3).reshape(Mb * T, Nb * T)[:Ap.R, :Bp.R]
