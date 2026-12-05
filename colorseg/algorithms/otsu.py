import numpy as np


def otsu(gray):
    """Maximize between-class variance over the 256-bin grayscale histogram."""
    hist = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    probability = hist / gray.size
    weight = np.cumsum(probability)
    mean = np.cumsum(probability * np.arange(256))
    denominator = weight * (1 - weight)
    variance = np.zeros(256)
    valid = denominator > 0
    variance[valid] = (mean[-1] * weight[valid] - mean[valid]) ** 2 / denominator[valid]
    threshold = int(np.argmax(variance))
    return (gray > threshold).astype(np.uint8) * 255, threshold, hist

