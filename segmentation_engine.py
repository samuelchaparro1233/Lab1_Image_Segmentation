import time
import numpy as np
import cv2
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.metrics import silhouette_score, davies_bouldin_score
import skfuzzy as fuzz
from skimage.segmentation import slic, mark_boundaries

class ImageSegmentationEngine:
    def __init__(self, image_path, max_dim=400):
        """
        Initializes the engine with an input image file.
        Resizes high-resolution images to max_dim to maintain fast execution.
        """
        self.image_path = image_path
        self.img_bgr = cv2.imread(image_path)
        if self.img_bgr is None:
            raise FileNotFoundError(f"Could not load image at {image_path}")
        
        if max_dim is not None:
            h, w = self.img_bgr.shape[:2]
            if max(h, w) > max_dim:
                scale = max_dim / float(max(h, w))
                new_w, new_h = int(w * scale), int(h * scale)
                self.img_bgr = cv2.resize(self.img_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)

        self.img_rgb = cv2.cvtColor(self.img_bgr, cv2.COLOR_BGR2RGB)
        self.img_lab = cv2.cvtColor(self.img_bgr, cv2.COLOR_BGR2LAB)
        self.height, self.width, _ = self.img_rgb.shape

    def build_feature_matrix(self, color_space="RGB", use_spatial=False, spatial_weight=1.0):
        """
        Builds normalized feature matrix for pixel-level clustering.
        Feature dimension: 3 (color only) or 5 (color + X, Y spatial coordinates).
        """
        if color_space.upper() == "RGB":
            color_data = self.img_rgb.astype(np.float32)
        elif color_space.upper() == "CIELAB":
            color_data = self.img_lab.astype(np.float32)
        else:
            raise ValueError("Unsupported color space. Choose 'RGB' or 'CIELab'.")

        h, w, _ = color_data.shape
        flat_color = color_data.reshape(-1, 3)

        if use_spatial:
            # Create grid of normalized coordinates [0, 1]
            y_coords, x_coords = np.indices((h, w))
            norm_x = (x_coords.flatten() / float(w)).astype(np.float32) * 255.0 * spatial_weight
            norm_y = (y_coords.flatten() / float(h)).astype(np.float32) * 255.0 * spatial_weight
            spatial_data = np.column_stack((norm_x, norm_y))
            features = np.hstack((flat_color, spatial_data))
        else:
            features = flat_color

        scaler = StandardScaler()
        normalized_features = scaler.fit_transform(features)
        return normalized_features, scaler

    def run_kmeans(self, k=5, color_space="RGB", use_spatial=False, spatial_weight=1.0):
        """
        Executes K-Means clustering.
        Returns: labels, quantized_image, execution_time
        """
        features, _ = self.build_feature_matrix(color_space, use_spatial, spatial_weight)
        
        start_time = time.time()
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = kmeans.fit_predict(features)
        exec_time = time.time() - start_time

        quantized_img = self._reconstruct_image(labels, k, color_space)
        return labels, quantized_img, exec_time, features

    def run_fuzzy_cmeans(self, k=5, color_space="RGB", use_spatial=False, spatial_weight=1.0, m=2.0):
        """
        Executes Fuzzy C-Means (FCM) clustering.
        Returns: labels, quantized_image, execution_time, membership_matrix
        """
        features, _ = self.build_feature_matrix(color_space, use_spatial, spatial_weight)
        
        start_time = time.time()
        # skfuzzy expects data shape (n_features, n_samples)
        cntr, u, u0, d, jm, p, fpc = fuzz.cmeans(
            features.T, c=k, m=m, error=0.005, maxiter=1000, init=None, seed=42
        )
        labels = np.argmax(u, axis=0)
        exec_time = time.time() - start_time

        quantized_img = self._reconstruct_image(labels, k, color_space)
        return labels, quantized_img, exec_time, features, u

    def run_slic_kmeans(self, k=5, n_segments=200, compactness=10.0, color_space="RGB"):
        """
        Executes SLIC Superpixel segmentation followed by K-Means on superpixel mean features.
        Returns: pixel_labels, quantized_image, exec_time, superpixel_boundaries
        """
        start_time = time.time()
        
        if color_space.upper() == "RGB":
            image_src = self.img_rgb
        else:
            image_src = self.img_lab

        # Generate SLIC superpixels
        segments = slic(image_src, n_segments=n_segments, compactness=compactness, start_label=0)
        num_superpixels = np.max(segments) + 1

        # Extract mean features per superpixel
        sp_features = []
        y_coords, x_coords = np.indices((self.height, self.width))

        for sp_id in range(num_superpixels):
            mask = (segments == sp_id)
            if not np.any(mask):
                sp_features.append([0, 0, 0, 0, 0])
                continue
            mean_color = image_src[mask].mean(axis=0)
            mean_x = x_coords[mask].mean() / float(self.width) * 255.0
            mean_y = y_coords[mask].mean() / float(self.height) * 255.0
            sp_features.append(np.hstack((mean_color, [mean_x, mean_y])))

        sp_features = np.array(sp_features)
        scaler = StandardScaler()
        sp_features_norm = scaler.fit_transform(sp_features)

        # Cluster superpixels
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        sp_labels = kmeans.fit_predict(sp_features_norm)

        # Map superpixel cluster labels back to pixel level
        pixel_labels = sp_labels[segments].flatten()
        exec_time = time.time() - start_time

        quantized_img = self._reconstruct_image(pixel_labels, k, color_space)
        sp_boundaries = mark_boundaries(self.img_rgb, segments)

        return pixel_labels, quantized_img, exec_time, sp_boundaries

    def evaluate_clustering(self, features, labels, max_samples=5000):
        """
        Calculates Silhouette Score and Davies-Bouldin Index.
        Subsamples data if larger than max_samples for fast evaluation.
        """
        n_samples = features.shape[0]
        if n_samples > max_samples:
            idx = np.random.choice(n_samples, max_samples, replace=False)
            sub_features = features[idx]
            sub_labels = labels[idx]
        else:
            sub_features = features
            sub_labels = labels

        # Ensure more than 1 unique label
        if len(np.unique(sub_labels)) <= 1:
            return 0.0, 999.0

        sil_score = float(silhouette_score(sub_features, sub_labels))
        db_score = float(davies_bouldin_score(sub_features, sub_labels))

        return sil_score, db_score

    def _reconstruct_image(self, labels, k, color_space="RGB"):
        """
        Reconstructs the color image by replacing each pixel color with the cluster mean RGB color.
        """
        labels_2d = labels.reshape((self.height, self.width))
        reconstructed = np.zeros_like(self.img_rgb)

        for cluster_id in range(k):
            mask = (labels_2d == cluster_id)
            if np.any(mask):
                mean_rgb = self.img_rgb[mask].mean(axis=0).astype(np.uint8)
                reconstructed[mask] = mean_rgb

        return reconstructed

    def create_color_mask(self, labels):
        """
        Generates a false-color segmentation mask visualization using jet colormap.
        """
        labels_2d = labels.reshape((self.height, self.width))
        norm_labels = (labels_2d.astype(np.float32) / float(labels.max() if labels.max() > 0 else 1) * 255.0).astype(np.uint8)
        colored_mask = cv2.applyColorMap(norm_labels, cv2.COLORMAP_JET)
        return cv2.cvtColor(colored_mask, cv2.COLOR_BGR2RGB)
