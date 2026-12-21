"""Run on Colab/PC. Makes the two files the board needs:
   lightglue_weights.npz  - all SuperPoint-LightGlue weights (float32)
   pairs.npz              - SuperPoint keypoints+descriptors of your image pairs, plus the
                            reference matches from the real (PyTorch) LightGlue, float and INT8.

usage: python export_for_board.py s1a.jpg s1b.jpg s2a.jpg s2b.jpg ...     (images in pairs)
needs int8_accuracy.py in the same folder.
"""
import sys, numpy as np, torch
from lightglue import LightGlue, SuperPoint
from lightglue.utils import load_image, rbd
from int8_accuracy import quantize

KP = 256
ext = SuperPoint(max_num_keypoints=KP).eval()
fl = LightGlue(features='superpoint').eval()
q, _ = quantize(fl)

np.savez('lightglue_weights.npz', **{k: v.numpy().astype(np.float32) for k, v in fl.state_dict().items()})
print('saved lightglue_weights.npz')

out, paths = {}, sys.argv[1:]
with torch.no_grad():
    for n, (a, b) in enumerate(zip(paths[0::2], paths[1::2])):
        f0, f1 = ext.extract(load_image(a)), ext.extract(load_image(b))
        for tag, f in (('0', f0), ('1', f1)):
            out[f'p{n}_kp{tag}'] = f['keypoints'][0].numpy().astype(np.float32)
            out[f'p{n}_desc{tag}'] = f['descriptors'][0].numpy().astype(np.float32)
            out[f'p{n}_size{tag}'] = f['image_size'][0].numpy().astype(np.float32)
        for name, model in (('float', fl), ('int8', q)):
            r = rbd(model({'image0': f0, 'image1': f1}))
            out[f'p{n}_ref_{name}'] = r['matches'].numpy().astype(np.int64)
            out[f'p{n}_stop_{name}'] = np.array(r['stop'])
        print(n, a, b, 'torch matches float', len(out[f'p{n}_ref_float']), 'int8', len(out[f'p{n}_ref_int8']))
out['n_pairs'] = np.array(len(paths) // 2)
np.savez('pairs.npz', **out)
print('saved pairs.npz')
