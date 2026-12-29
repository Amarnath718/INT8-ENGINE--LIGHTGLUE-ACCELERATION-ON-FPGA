#!/usr/bin/env python
# coding: utf-8

# In[1]:


import sys, time
sys.path.append('/home/xilinx/jupyter_notebooks/mm_tile')
import numpy as np
from pynq import Overlay
ol = Overlay('/home/xilinx/jupyter_notebooks/mm_tile/mm_tile.bit')
print(list(ol.ip_dict.keys()))


# In[2]:


from tile_driver import PynqTileEngine, matmul_nt
eng = PynqTileEngine('/home/xilinx/jupyter_notebooks/mm_tile/mm_tile.bit')
rng = np.random.default_rng(0)
A  = rng.integers(-128, 128, (64, 64), dtype=np.int8)
Bt = rng.integers(-128, 128, (64, 64), dtype=np.int8)
C   = matmul_nt(A, Bt, eng)
ref = A.astype(np.int32) @ Bt.astype(np.int32).T
print("exact match:", np.array_equal(C, ref))


# In[3]:


A  = rng.integers(-128, 128, (64, 512), dtype=np.int8)
Bt = rng.integers(-128, 128, (64, 512), dtype=np.int8)
ref = A.astype(np.int32) @ Bt.astype(np.int32).T
print("kt=8 exact:", np.array_equal(matmul_nt(A, Bt, eng), ref))

def bench(f, n=20):
    f(); t = time.perf_counter()
    for _ in range(n): f()
    return (time.perf_counter() - t) / n * 1e3
print("FPGA (incl. Python overhead): %.3f ms" % bench(lambda: matmul_nt(A, Bt, eng)))
print("ARM NumPy int32:              %.3f ms" % bench(lambda: A.astype(np.int32) @ Bt.astype(np.int32).T))


# In[4]:


Af = A.astype(np.float32); Bf = Bt.astype(np.float32)
Ai = A.astype(np.int32);   Bi = Bt.astype(np.int32)
print("ARM NumPy float32:               %.3f ms" % bench(lambda: Af @ Bf.T))
print("ARM NumPy int32 (no conversion): %.3f ms" % bench(lambda: Ai @ Bi.T))

# engine call only, with pre-packed tiles (no padding/reshape in the timing)
kt = 8
a_t = np.ascontiguousarray(A.reshape(64, kt, 64).transpose(1, 0, 2))
b_t = np.ascontiguousarray(Bt.reshape(64, kt, 64).transpose(1, 0, 2))
print("engine.run only:                 %.3f ms" % bench(lambda: eng.run(a_t, b_t, kt)))
print("matmul_nt wrapper:               %.3f ms" % bench(lambda: matmul_nt(A, Bt, eng)))


# In[5]:


import sys, time
sys.path.append('/home/xilinx/jupyter_notebooks/mm_tile')
import numpy as np
from tile_driver_fast import FastTileEngine
from tile_driver import PynqTileEngine, matmul_nt

BIT = '/home/xilinx/jupyter_notebooks/mm_tile/mm_tile.bit'
fast = FastTileEngine(BIT)                      # loads the overlay
old  = PynqTileEngine(BIT)

def bench(f, n=10):
    f(); t = time.perf_counter()
    for _ in range(n): f()
    return (time.perf_counter() - t) / n * 1e3

rng = np.random.default_rng(0)
# LightGlue-sized linear layer: 256 keypoints, Wqkv 256 -> 768  (x @ W.T)
x = rng.integers(-128, 128, (256, 256), dtype=np.int8)
W = rng.integers(-128, 128, (768, 256), dtype=np.int8)
ref = x.astype(np.int32) @ W.astype(np.int32).T
Wp = fast.pack(W)                                # weights packed once

print("exact (fast):", np.array_equal(fast.matmul_nt(x, Wp), ref))
print("old driver:            %.2f ms" % bench(lambda: matmul_nt(x, W, old), 3))
print("fast, weights packed:  %.2f ms" % bench(lambda: fast.matmul_nt(x, Wp)))
print("fast, packing each:    %.2f ms" % bench(lambda: fast.matmul_nt(x, W)))
xf, Wf = x.astype(np.float32), W.astype(np.float32)
print("ARM NumPy float32:     %.2f ms" % bench(lambda: xf @ Wf.T))


# In[6]:


import time, numpy as np
from tile_driver_fast import FastTileEngine

from pynq import Clocks
Clocks.fclk0_mhz = 100
print("PL clock now: %.1f MHz" % Clocks.fclk0_mhz)

BIT = '/home/xilinx/jupyter_notebooks/mm_tile/mm_tile.bit'
fast = FastTileEngine(BIT)
print("new driver loaded:", fast._arr is not None)     # must print True

rng = np.random.default_rng(0)
def one_tile(kt, n=200):
    A = rng.integers(-128, 128, (64, 64 * kt), dtype=np.int8)
    B = rng.integers(-128, 128, (64, 64 * kt), dtype=np.int8)
    Ap, Bp = fast.pack(A), fast.pack(B)
    fast.matmul_nt(Ap, Bp)                              # warm-up
    t = time.perf_counter()
    for _ in range(n):
        fast.matmul_nt(Ap, Bp)
    return (time.perf_counter() - t) / n * 1e3

for kt in (1, 2, 4, 8):
    print("kt=%d: %.3f ms per tile call" % (kt, one_tile(kt)))


# In[7]:


from pynq import Clocks
print("PL clock fclk0: %.1f MHz" % Clocks.fclk0_mhz)

arr = fast._arr
def raw_start_poll(kt, n=300):
    A = rng.integers(-128, 128, (64, 64 * kt), dtype=np.int8)
    B = rng.integers(-128, 128, (64, 64 * kt), dtype=np.int8)
    fast.matmul_nt(fast.pack(A), fast.pack(B))   # leaves addresses and kt programmed in the IP
    t = time.perf_counter()
    for _ in range(n):
        arr[0] = 1                               # ap_start
        while (arr[0] & 4) == 0:                 # wait for ap_idle
            pass
    return (time.perf_counter() - t) / n * 1e3

for kt in (1, 4, 8):
    print("raw start+poll, kt=%d: %.3f ms" % (kt, raw_start_poll(kt)))


# In[8]:


import time, numpy as np
from tile_driver_fast import FastTileEngine
fast = FastTileEngine('/home/xilinx/jupyter_notebooks/mm_tile/mm_tile.bit')
from pynq import Clocks; Clocks.fclk0_mhz = 100
print("PL clock: %.1f MHz" % Clocks.fclk0_mhz)

def bench(f, n=10):
    f(); t = time.perf_counter()
    for _ in range(n): f()
    return (time.perf_counter() - t) / n * 1e3

rng = np.random.default_rng(0)
x = rng.integers(-128, 128, (256, 256), dtype=np.int8)
W = rng.integers(-128, 128, (768, 256), dtype=np.int8)
ref = x.astype(np.int32) @ W.astype(np.int32).T
Wp = fast.pack(W)
print("exact:", np.array_equal(fast.matmul_nt(x, Wp), ref))
print("fast, weights packed: %.2f ms" % bench(lambda: fast.matmul_nt(x, Wp)))
xf, Wf = x.astype(np.float32), W.astype(np.float32)
print("ARM NumPy float32:    %.2f ms" % bench(lambda: xf @ Wf.T))


# In[10]:


import time, numpy as np
from tile_driver_fast import FastTileEngine
fast = FastTileEngine('/home/xilinx/jupyter_notebooks/mm_tile/mm_tile.bit')
from pynq import Clocks; Clocks.fclk0_mhz = 100

rng = np.random.default_rng(0)
x = rng.integers(-128, 128, (256, 256), dtype=np.int8)
W = rng.integers(-128, 128, (768, 256), dtype=np.int8)
Wp = fast.pack(W)

ref = x.astype(np.int32) @ W.astype(np.int32).T            # <-- the check starts here
print("exact:", np.array_equal(fast.matmul_nt(x, Wp), ref)) # <-- it must print True

fast.matmul_nt(x, Wp)                                       # warm-up
t = time.perf_counter()
for _ in range(10):
    fast.matmul_nt(x, Wp)
print("total per call: %.2f ms" % ((time.perf_counter() - t) / 10 * 1e3))
print({k: round(v, 2) for k, v in fast.last.items()})


# In[1]:


get_ipython().system('python3 lightglue_numpy.py lightglue_weights.npz pairs.npz --mode float')


# In[2]:


get_ipython().system('python3 lightglue_numpy.py lightglue_weights.npz pairs.npz --mode fpga --bit mm_tile.bit')


# In[3]:


get_ipython().system('python3 lightglue_numpy.py lightglue_weights.npz pairs.npz --mode int8sim --repeat 1')


# In[1]:


get_ipython().system('python3 lightglue_numpy.py lightglue_weights.npz pairs.npz --mode fpga --bit mm_tile.bit --repeat 1 --profile')


# In[1]:


get_ipython().system('python3 bench_ops.py')


# In[2]:


get_ipython().system('python3 lightglue_numpy.py lightglue_weights.npz pairs.npz --mode float --gelu new --repeat 1 --profile | tee float_v2.txt')


# In[1]:


get_ipython().system('python3 lightglue_numpy.py lightglue_weights.npz pairs.npz --mode fpga --bit mm_tile.bit --gelu new --repeat 1 --profile | tee fpga_v2.txt')


# In[2]:


get_ipython().system('OPENBLAS_NUM_THREADS=1 python3 -c "import numpy as np,time;a=np.random.rand(256,512).astype(np.float32);b=np.random.rand(512,768).astype(np.float32);a@b;t=time.perf_counter();[a@b for _ in range(20)];print((time.perf_counter()-t)/20*1e3,\'ms\')"')


# In[3]:


get_ipython().system('OPENBLAS_NUM_THREADS=2 python3 -c "import numpy as np,time;a=np.random.rand(256,512).astype(np.float32);b=np.random.rand(512,768).astype(np.float32);a@b;t=time.perf_counter();[a@b for _ in range(20)];print((time.perf_counter()-t)/20*1e3,\'ms\')"')


# In[4]:


import numpy as np, time, threading
a=np.random.rand(256,512).astype(np.float32); b=np.random.rand(512,768).astype(np.float32)
a@b
def run(n=20):
    for _ in range(n): a@b
t=time.perf_counter(); run(); one=time.perf_counter()-t
th=[threading.Thread(target=run) for _ in range(2)]
t=time.perf_counter(); [x.start() for x in th]; [x.join() for x in th]; two=time.perf_counter()-t
print('one thread:', round(one,2), 's | two threads, double the work:', round(two,2), 's')


# In[ ]:




