---
target: viour/images.py
lang: python
test: tests/cards/test_images.py
---
Compares pictures. Binary data in, no files.
- `read_ppm(data)`: `data` is bytes of a P6 (binary) or P3 (text) picture with the maximum value 255. The header fields are separated by any white space; comments go from `#` to the end of the line. In P6 exactly one white-space byte stands between the maximum value and the pixel bytes (the pixel bytes may themselves look like white space). Returns (width, height, bytes of the pixels, 3 per pixel). Raises ValueError when the format is another one, the maximum is not 255, or pixels are missing.
- `compare(a, b)`: two results of read_ppm. Raises ValueError when the sizes differ. Returns a dict: 'identical' (bool), 'max_diff' (largest absolute difference of one channel), 'mse' (mean of the squared differences over all channels), 'psnr' (10 * log10(255 * 255 / mse), or float('inf') when identical), 'different_pixels' (number of pixels with any difference).
