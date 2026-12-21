// mm_tile v2: INT8 64x64 tile engine, C[64x64] = A[64xK] . Bt[64xK]^T, K = kt*64.
// Function-level DATAFLOW: every stage loops over ALL K-slices itself and the
// stages are connected by streams, so loading slice t+1 overlaps computing slice t.
// Accumulation over slices happens inside the compute stage; only the final
// INT32 results are streamed to the writer.
#include <stdint.h>
#include <stddef.h>
#include <hls_stream.h>

#define T 64

struct row_t { int8_t v[T]; };          // one 64-byte tile row (512 bits)

// Read kt*64 rows (8 x 64-bit words each) from DDR and stream them as rows.
static void load_rows(const uint64_t *src, int kt, hls::stream<row_t> &s) {
    row_t row;
    const int n = kt * T * 8;
    load: for (int idx = 0; idx < n; idx++) {
#pragma HLS PIPELINE II=1
#pragma HLS LOOP_TRIPCOUNT min=512 max=4096
        uint64_t word = src[idx];
        int w = idx & 7;
        for (int b = 0; b < 8; b++) {
#pragma HLS UNROLL
            row.v[w * 8 + b] = (int8_t)(word >> (8 * b));
        }
        if (w == 7) s.write(row);
    }
}

// Per slice: read one A tile and one Bt tile into local buffers, then do the
// 64x64 outputs at 64 MACs per clock, adding into acc. On the last slice the
// finished value goes to the output stream.
static void compute(hls::stream<row_t> &sa, hls::stream<row_t> &sb, int kt,
                    hls::stream<int32_t> &out) {
    int8_t a[T][T];
    int8_t bt[T][T];
#pragma HLS ARRAY_PARTITION variable=a  complete dim=2
#pragma HLS ARRAY_PARTITION variable=bt complete dim=2
#pragma HLS BIND_STORAGE variable=a  type=ram_1p impl=lutram
#pragma HLS BIND_STORAGE variable=bt type=ram_1p impl=lutram
    int32_t acc[T][T];
#pragma HLS DEPENDENCE variable=acc inter false

    slices: for (int t = 0; t < kt; t++) {
#pragma HLS LOOP_TRIPCOUNT min=1 max=8
        read_tile: for (int r = 0; r < T; r++) {
#pragma HLS PIPELINE II=1
            row_t x = sa.read();
            row_t y = sb.read();
            for (int k = 0; k < T; k++) {
#pragma HLS UNROLL
                a[r][k]  = x.v[k];
                bt[r][k] = y.v[k];
            }
        }
        rows_cols: for (int idx = 0; idx < T * T; idx++) {
#pragma HLS PIPELINE II=1
            int i = idx >> 6;
            int j = idx & 63;
            int32_t sum = 0;
            for (int k = 0; k < T; k++) {
#pragma HLS UNROLL
                sum += (int32_t)a[i][k] * (int32_t)bt[j][k];
            }
            int32_t prev = (t == 0) ? 0 : acc[i][j];
            int32_t tot = prev + sum;
            if (t == kt - 1) out.write(tot);
            else acc[i][j] = tot;
        }
    }
}

static void write_c(hls::stream<int32_t> &out, int32_t *C) {
    write_c: for (int idx = 0; idx < T * T; idx++) {
#pragma HLS PIPELINE II=1
        C[idx] = out.read();
    }
}

void mm_tile(const uint64_t *A, const uint64_t *Bt, int32_t *C, int kt) {
#pragma HLS INTERFACE mode=m_axi port=A  offset=slave bundle=gmemA depth=4096
#pragma HLS INTERFACE mode=m_axi port=Bt offset=slave bundle=gmemB depth=4096
#pragma HLS INTERFACE mode=m_axi port=C  offset=slave bundle=gmemC depth=4096
#pragma HLS INTERFACE mode=s_axilite port=A  bundle=control
#pragma HLS INTERFACE mode=s_axilite port=Bt bundle=control
#pragma HLS INTERFACE mode=s_axilite port=C  bundle=control
#pragma HLS INTERFACE mode=s_axilite port=kt bundle=control
#pragma HLS INTERFACE mode=s_axilite port=return bundle=control
#pragma HLS DATAFLOW
    hls::stream<row_t> sa("sa"), sb("sb");
    hls::stream<int32_t> out("out");
#pragma HLS STREAM variable=sa  depth=128
#pragma HLS STREAM variable=sb  depth=128
#pragma HLS STREAM variable=out depth=16

    load_rows(A,  kt, sa);
    load_rows(Bt, kt, sb);
    compute(sa, sb, kt, out);
    write_c(out, C);
}
