"""Float vs INT8 LightGlue (SuperPoint) accuracy test.

Every nn.Linear inside LightGlue (Wqkv, out_proj, FFN) is replaced by the same arithmetic the
FPGA engine does: int8 activations (dynamic per-tensor scale) x int8 weights (per-output-channel
scale), int32 accumulate, then rescale to float. Softmax/LayerNorm/GELU stay float (ARM).

usage: python int8_accuracy.py img0.jpg img1.jpg [img2.jpg img3.jpg ...]   (pairs, in order)
"""
import sys, copy, numpy as np, torch, torch.nn as nn, cv2
from lightglue import LightGlue, SuperPoint
from lightglue.utils import load_image, rbd

class Int8Linear(nn.Module):
    def __init__(self, lin):
        super().__init__()
        w = lin.weight.data
        self.ws = (w.abs().amax(1, keepdim=True) / 127).clamp(min=1e-8)      # per output channel
        self.wq = torch.round(w / self.ws).clamp(-127, 127)                   # int8 values
        self.bias = None if lin.bias is None else lin.bias.data.clone()
    def forward(self, x):
        xs = (x.abs().amax() / 127).clamp(min=1e-8)                           # per tensor, dynamic
        xq = torch.round(x / xs).clamp(-127, 127)
        # int8*int8 sums stay < 2^24 for K<=512, so float32 matmul on integers is exact (= int32 acc)
        acc = xq @ self.wq.t()
        y = acc * xs * self.ws.t()
        return y if self.bias is None else y + self.bias

def quantize(model):
    m = copy.deepcopy(model)
    n = 0
    def rec(mod):
        nonlocal n
        for name, ch in mod.named_children():
            if isinstance(ch, nn.Linear):
                setattr(mod, name, Int8Linear(ch)); n += 1
            else:
                rec(ch)
    rec(m.transformers if hasattr(m, 'transformers') else m)
    return m, n

def match(extractor, matcher, i0, i1, dev):
    f0, f1 = extractor.extract(i0.to(dev)), extractor.extract(i1.to(dev))
    out = matcher({'image0': f0, 'image1': f1})
    f0, f1, out = [rbd(x) for x in (f0, f1, out)]
    mt = out['matches']
    return f0['keypoints'][mt[:, 0]].cpu().numpy(), f1['keypoints'][mt[:, 1]].cpu().numpy()

def quality(p0, p1):
    """inlier count / ratio from RANSAC fundamental matrix (no ground truth needed)."""
    if len(p0) < 8: return 0, 0.0
    F, mask = cv2.findFundamentalMat(p0, p1, cv2.USAC_MAGSAC, 1.0, 0.999)
    k = 0 if mask is None else int(mask.sum())
    return k, k / len(p0)

if __name__ == '__main__':
    dev = 'cpu'
    ext = SuperPoint(max_num_keypoints=256).eval().to(dev)    # 256 keypoints, as in the board test
    fl = LightGlue(features='superpoint').eval().to(dev)
    q, n = quantize(fl)
    print(f'replaced {n} Linear layers with INT8')
    paths = sys.argv[1:]
    rows = []
    with torch.no_grad():
        for a, b in zip(paths[0::2], paths[1::2]):
            i0, i1 = load_image(a), load_image(b)
            pf = match(ext, fl, i0, i1, dev); pq = match(ext, q, i0, i1, dev)
            kf, rf = quality(*pf); kq, rq = quality(*pq)
            sf = {tuple(map(int, x)) for x in np.hstack(pf)}; sq = {tuple(map(int, x)) for x in np.hstack(pq)}
            same = len(sf & sq) / max(len(sf), 1)
            rows.append((len(pf[0]), len(pq[0]), kf, kq, same))
            print(f'{a.split("/")[-1]}: matches fp32 {len(pf[0])} int8 {len(pq[0])} | RANSAC inliers fp32 {kf} int8 {kq} | same matches {same:.1%}')
    r = np.array(rows, float)
    print(f'\nMEAN  matches fp32 {r[:,0].mean():.1f} int8 {r[:,1].mean():.1f}  ({(r[:,1].sum()/r[:,0].sum()-1)*100:+.1f}%)')
    print(f'      inliers fp32 {r[:,2].mean():.1f} int8 {r[:,3].mean():.1f}  ({(r[:,3].sum()/max(r[:,2].sum(),1)-1)*100:+.1f}%)')
    print(f'      identical matches {r[:,4].mean():.1%}')
