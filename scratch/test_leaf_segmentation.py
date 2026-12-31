import os
import sys
import numpy as np
from PIL import Image

def extract_leaf_aspect_ratio(img: Image.Image):
    """
    Attempt to extract leaf region geometry using botanical color thresholding.
    Returns (aspect_ratio, method_status, details)
    """
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    
    # Excess Green Index (ExG) + Botanical Hue Mask
    # ExG = 2G - R - B
    exg = 2.0 * G - R - B
    # Botanical tissue mask: green or yellowish-green
    # Condition: ExG > 10 and G > R * 0.85 and G > B * 1.05
    mask = (exg > 10.0) & (G > R * 0.8) & (G > B * 0.9)
    
    # Also include chlorotic/brown tissue: (R > 50, G > 40, B < 80, R > B * 1.2)
    brown_mask = (R > 60.0) & (G > 40.0) & (B < R * 0.8) & (np.abs(R - G) < 40.0)
    botanical_mask = mask | brown_mask
    
    total_pixels = img.width * img.height
    botanical_pixels = int(np.sum(botanical_mask))
    coverage = botanical_pixels / max(total_pixels, 1)
    
    if coverage < 0.05:
        # Less than 5% botanical tissue detected - segmentation unreliable
        return None, "SEGMENTATION_UNRELIABLE_LOW_COVERAGE", {"coverage": coverage}
    
    # Find bounding box of positive mask pixels
    y_indices, x_indices = np.where(botanical_mask)
    if len(y_indices) == 0:
        return None, "SEGMENTATION_FAILED", {}
        
    min_x, max_x = int(np.min(x_indices)), int(np.max(x_indices))
    min_y, max_y = int(np.min(y_indices)), int(np.max(y_indices))
    
    leaf_w = max_x - min_x + 1
    leaf_h = max_y - min_y + 1
    
    # Bounding box aspect ratio (axis-aligned)
    # Note: If leaf is oriented diagonally (e.g. 45 deg), axis-aligned bounding box will be square!
    # Let's also compute covariance / PCA orientation or second central moments:
    x_centered = x_indices - np.mean(x_indices)
    y_centered = y_indices - np.mean(y_indices)
    cov = np.cov(x_centered, y_centered)
    
    if cov.shape == (2, 2):
        eigenvalues = np.linalg.eigvals(cov)
        # Eigenvalues represent variance along principal axes
        lambda1, lambda2 = max(eigenvalues), min(eigenvalues)
        if lambda2 > 1e-4:
            # Elliptical aspect ratio along principal component axes!
            pca_aspect_ratio = float(np.sqrt(lambda1 / lambda2))
        else:
            pca_aspect_ratio = 10.0
    else:
        pca_aspect_ratio = float(max(leaf_w, leaf_h) / max(min(leaf_w, leaf_h), 1))
        
    return pca_aspect_ratio, "SUCCESS", {
        "coverage": round(coverage, 4),
        "bbox": [min_x, min_y, leaf_w, leaf_h],
        "axis_aligned_aspect_ratio": round(max(leaf_w, leaf_h) / max(min(leaf_w, leaf_h), 1), 2),
        "pca_aspect_ratio": round(pca_aspect_ratio, 2)
    }

if __name__ == "__main__":
    # Test 1: Square canvas with narrow vertical blade
    sq_rice = Image.new("RGB", (512, 512), (255, 255, 255))
    for y in range(50, 460):
        for x in range(240, 270):
            sq_rice.putpixel((x, y), (34, 139, 34))
            
    ratio, status, details = extract_leaf_aspect_ratio(sq_rice)
    print("Square canvas narrow vertical leaf:", ratio, status, details)
    
    # Test 2: Diagonal narrow blade (45 deg)
    diag_rice = Image.new("RGB", (512, 512), (255, 255, 255))
    for t in range(50, 460):
        for offset in range(-15, 15):
            x = int(t + offset)
            y = int(t - offset)
            if 0 <= x < 512 and 0 <= y < 512:
                diag_rice.putpixel((x, y), (34, 139, 34))
    ratio, status, details = extract_leaf_aspect_ratio(diag_rice)
    print("Diagonal 45 deg narrow leaf:", ratio, status, details)

    # Test 3: Real test leaf (test_fixtures_colab/test_leaf.jpg)
    if os.path.exists("test_fixtures_colab/test_leaf.jpg"):
        im = Image.open("test_fixtures_colab/test_leaf.jpg")
        ratio, status, details = extract_leaf_aspect_ratio(im)
        print("Real test leaf:", ratio, status, details)
