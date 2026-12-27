# Changelog

All notable changes to the `crop-disease-diagnosis` skill will be documented in this file.

## [1.0.0] - 2026-12-22
### Added
- Created `SKILL.md`, `README.md`, `LICENSE`, and `CHANGELOG.md`.
- Added structured `references/` knowledge base for:
  - Crops: Cotton, Soybean, Onion, Tomato, Chilli.
  - Symptoms: Leaf Spots, Yellowing, Root Rot, Wilting.
  - Treatments: Biological Control, Preventive Measures, Approved Pesticide Guidance.
  - Official Sources list (`sources.md`).
- Added Python utility scripts: `build_index.py`, `diagnose.py`, and `image_check.py`.
- Added `examples/` conversations and expected JSON outputs.
- Added automated validation suite in `tests/test_skill.py`.
