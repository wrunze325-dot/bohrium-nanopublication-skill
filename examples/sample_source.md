# SteelMesh-Net: A Lightweight Convolutional Baseline for Wafer-Map Defect Classification

**Metadata (synthetic).** Authors: A. Example, B. Sample (fictional). Year: 2025. Venue: *Synthetic Materials for Skill Self-Test*. Identifier: `synthetic:wafer-steelmesh-2025`. Format: single page, one text layer, page number 1.

> **This document is synthetic.** It was written only to demonstrate and self-test the `nanopublication-claims` Skill. It is **not** a real publication, the authors are fictional, and every number below is invented for illustration. Do not cite it and do not treat its contents as a scientific finding. The official evaluation cases are supplied by the platform and are unrelated to this file.

## 1. Abstract

Wafer-map defect classification assigns each patterned wafer to one of several defect categories before electrical test. We introduce SteelMesh-Net, a lightweight convolutional network with 1.2 million parameters, and compare it with a ResNet-18 baseline on the WaferMap-6k dataset. SteelMesh-Net reaches 94.1% top-1 accuracy and a macro-F1 of 0.932 on the held-out test split, while ResNet-18 reaches 92.8% accuracy and a macro-F1 of 0.914. On a single T4 GPU the smaller model requires 6.4 ms per wafer, against 11.7 ms for the baseline. The gain is limited to maps with at most three defect clusters.

## 2. Background

A defect cluster is a connected region of failing dies that survives the manufacturer's binning step. Defect density and yield loss are strongly correlated across production lines, but this correlation does not establish that density causes yield loss. Most published wafer-map classifiers are trained on fewer than ten defect classes and evaluated with a single random split.

## 3. Data

WaferMap-6k contains 6,000 wafer maps collected from two fabrication lines between 2021 and 2023, and every map carries one of six defect categories assigned by process engineers. We use a stratified split of 4,200 training, 900 validation and 900 test maps, and we fix the random seed at 13. All maps are resampled to 64×64 pixels before training. We assume that both fabrication lines share the same defect semantics, and we did not test this assumption.

## 4. Method

SteelMesh-Net is a six-layer convolutional network that replaces the 7×7 stem of ResNet-18 with a 3×3 stem followed by a depthwise separable block. Training uses cross-entropy loss, the AdamW optimizer with a learning rate of 3e-4, and 40 epochs at a batch size of 64. Both models share the same training recipe and the same input resolution. SteelMesh-Net is an instance of a depthwise separable convolutional network, because every convolution after the stem is factorized into a depthwise and a pointwise step. The depthwise separable block is part of the stem design rather than a separate classification head.

## 5. Results

We report every number on the held-out test split and never on the validation split. On the held-out test split of 900 maps, SteelMesh-Net outperforms ResNet-18 by 1.3 accuracy points. The improvement falls to 0.2 accuracy points on maps that contain more than three defect clusters. Macro-F1 increases from 0.914 to 0.932. Inference latency decreases from 11.7 ms to 6.4 ms per wafer on the same T4 GPU. SteelMesh-Net underperforms the baseline on the rarest defect class, with recall of 0.71 against 0.78. In an ablation, removing the depthwise separable block reduces test accuracy to 93.0%. Because the depthwise separable block lowers the parameter count, the latency reduction follows from the smaller stem, and we do not claim that the block itself speeds up inference.

## 6. Discussion

Contrary to our expectation, the lighter model did not lose accuracy on the validation split. Parameter count and inference latency are associated with deployment cost, although our measurements come from a single GPU model. Our accuracy figures support the claim that a smaller stem is sufficient for 64×64 wafer maps. The depthwise separable block may improve accuracy on maps with few defect clusters, but our evidence covers six categories only.

## 7. Limitations

Our evaluation covers a single dataset and one GPU model, so the latency numbers do not transfer to other hardware. Labels were assigned by process engineers, and inter-annotator agreement was not measured. We did not evaluate maps from lines that carry more than six defect categories.

## 8. Conclusion

A lightweight convolutional network with a smaller stem is a practical baseline for wafer-map defect classification when the label space is small and the input resolution is fixed.
