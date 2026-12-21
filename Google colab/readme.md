* The Colab part prepared everything the board can't make for itself, because the board can't run PyTorch. It did four things:

 * Ran the real LightGlue as a reference. SuperPoint and LightGlue ran in PyTorch on your 10 photo pairs, in float and in INT8. The INT8 accuracy test showed matches within about 1% of float32.
 * Saved LightGlue's weights. lightglue_weights.npz holds all the learned numbers, so the NumPy version on the board can behave exactly like the real model.
 * Saved the image features. pairs.npz holds the SuperPoint keypoints and descriptors for each of your images, so the board doesn't need to run SuperPoint. It also holds the correct matches from the real LightGlue, so the board can check its own results against them.
 * Made the comparison fair. Because both board runs read the same pairs.npz, the ARM-only and FPGA runs do identical work on identical inputs. The only difference is where the matrix multiplications run.
