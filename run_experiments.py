import os
import glob
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import cv2

from segmentation_engine import ImageSegmentationEngine

def run_all_experiments():
    images_dir = os.path.join("data", "images")
    output_dir = os.path.join("results")
    plots_dir = os.path.join(output_dir, "plots")
    masks_dir = os.path.join(output_dir, "masks")

    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(plots_dir, exist_ok=True)
    os.makedirs(masks_dir, exist_ok=True)

    valid_exts = ("*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp")
    image_files = []
    for ext in valid_exts:
        image_files.extend(glob.glob(os.path.join(images_dir, ext)))
    image_files = sorted(image_files)

    if not image_files:
        print("No images found in data/images! Generating dataset first...")
        from data.generate_dataset import main as gen_dataset
        gen_dataset()
        for ext in valid_exts:
            image_files.extend(glob.glob(os.path.join(images_dir, ext)))
        image_files = sorted(image_files)

    results = []

    print(f"Found {len(image_files)} test images. Starting experiment suite...\n")

    for img_path in image_files:
        img_name = os.path.splitext(os.path.basename(img_path))[0]
        print(f"================ Processing Image: {img_name} ================")
        engine = ImageSegmentationEngine(img_path)

        configs = [
            {"name": "KMeans_RGB_NoSpatial", "method": "kmeans", "color": "RGB", "spatial": False},
            {"name": "KMeans_CIELAB_NoSpatial", "method": "kmeans", "color": "CIELab", "spatial": False},
            {"name": "KMeans_RGB_Spatial", "method": "kmeans", "color": "RGB", "spatial": True},
            {"name": "KMeans_CIELAB_Spatial", "method": "kmeans", "color": "CIELab", "spatial": True},
            {"name": "FCM_RGB_Spatial", "method": "fcm", "color": "RGB", "spatial": True},
            {"name": "SLIC_KMeans_RGB", "method": "slic", "color": "RGB", "spatial": True},
        ]

        # Dictionary to store outputs for plotting
        quant_outputs = {}

        for k in [3, 5, 8]:
            for cfg in configs:
                cfg_name = cfg["name"]
                method = cfg["method"]
                color_space = cfg["color"]
                use_spatial = cfg["spatial"]

                if method == "kmeans":
                    labels, quant_img, exec_time, features = engine.run_kmeans(
                        k=k, color_space=color_space, use_spatial=use_spatial
                    )
                elif method == "fcm":
                    labels, quant_img, exec_time, features, u = engine.run_fuzzy_cmeans(
                        k=k, color_space=color_space, use_spatial=use_spatial
                    )
                elif method == "slic":
                    labels, quant_img, exec_time, sp_bound = engine.run_slic_kmeans(
                        k=k, n_segments=250, color_space=color_space
                    )
                    features, _ = engine.build_feature_matrix(color_space=color_space, use_spatial=True)

                sil_score, db_score = engine.evaluate_clustering(features, labels)

                print(f"  [Img: {img_name}] Config: {cfg_name:<24} K={k} | "
                      f"Time: {exec_time*1000:6.2f} ms | Silhouette: {sil_score:6.3f} | Davies-Bouldin: {db_score:6.3f}")

                results.append({
                    "Image": img_name,
                    "Config": cfg_name,
                    "Method": method.upper(),
                    "ColorSpace": color_space,
                    "Spatial": use_spatial,
                    "K": k,
                    "ExecutionTime_ms": round(exec_time * 1000, 2),
                    "SilhouetteScore": round(sil_score, 4),
                    "DaviesBouldinIndex": round(db_score, 4)
                })

                # Store image output for visualization
                key = (cfg_name, k)
                if method == "slic":
                    quant_outputs[key] = (sp_bound, sil_score, db_score)
                else:
                    quant_outputs[key] = (quant_img, sil_score, db_score)

                # Save individual color mask for ALL K values
                color_mask = engine.create_color_mask(labels)
                mask_filename = os.path.join(masks_dir, f"{img_name}_{cfg_name}_k{k}.png")
                cv2.imwrite(mask_filename, cv2.cvtColor(color_mask, cv2.COLOR_RGB2BGR))

        # -------------------------------------------------------------
        # FIGURE 1: 2x4 Grid layout comparing all 6 configs for K=5 (No blank cells!)
        # -------------------------------------------------------------
        fig, axes = plt.subplots(2, 4, figsize=(16, 8))
        fig.suptitle(f"Segmentation Config Comparison for '{img_name}' (K=5)", fontsize=15, fontweight='bold')

        # Subplot (0,0): Original RGB
        axes[0, 0].imshow(engine.img_rgb)
        axes[0, 0].set_title("Original RGB", fontsize=11, fontweight='bold')
        axes[0, 0].axis("off")

        # Subplot (0,1): Original CIELab
        axes[0, 1].imshow(cv2.cvtColor(engine.img_lab, cv2.COLOR_LAB2RGB))
        axes[0, 1].set_title("Original CIELab", fontsize=11, fontweight='bold')
        axes[0, 1].axis("off")

        # Subplots (0,2), (0,3), (1,0), (1,1), (1,2), (1,3): 6 Configs
        grid_positions = [(0, 2), (0, 3), (1, 0), (1, 1), (1, 2), (1, 3)]
        for idx, cfg in enumerate(configs):
            cfg_name = cfg["name"]
            r, c = grid_positions[idx]
            img_out, sil, db = quant_outputs[(cfg_name, 5)]

            if cfg["method"] == "slic":
                axes[r, c].imshow((img_out * 255).astype(np.uint8))
                axes[r, c].set_title(f"{cfg_name}\n(SLIC Superpixels)", fontsize=10)
            else:
                axes[r, c].imshow(img_out)
                axes[r, c].set_title(f"{cfg_name}\nSil: {sil:.2f} | DB: {db:.2f}", fontsize=10)
            axes[r, c].axis("off")

        plt.tight_layout()
        plot_path = os.path.join(plots_dir, f"comparison_{img_name}.png")
        plt.savefig(plot_path, dpi=200, bbox_inches='tight')
        plt.close()
        print(f"  Saved filled 2x4 comparison grid to {plot_path}")

        # -------------------------------------------------------------
        # FIGURE 2: 3x3 Grid layout comparing Cluster Counts K in {3, 5, 8}
        # -------------------------------------------------------------
        fig_k, axes_k = plt.subplots(3, 3, figsize=(14, 11))
        fig_k.suptitle(f"Cluster Count Comparison (K=3 vs K=5 vs K=8) for '{img_name}'", fontsize=15, fontweight='bold')

        eval_configs = ["KMeans_RGB_NoSpatial", "KMeans_CIELAB_Spatial", "SLIC_KMeans_RGB"]
        col_names = ["KMeans RGB (No Spatial)", "KMeans CIELab (Spatial 5D)", "SLIC Superpixels + KMeans"]

        for row_idx, k_val in enumerate([3, 5, 8]):
            for col_idx, cfg_name in enumerate(eval_configs):
                ax = axes_k[row_idx, col_idx]
                img_out, sil, db = quant_outputs[(cfg_name, k_val)]
                
                if "SLIC" in cfg_name:
                    ax.imshow((img_out * 255).astype(np.uint8))
                else:
                    ax.imshow(img_out)

                ax.set_title(f"{col_names[col_idx]} | K={k_val}\nSil: {sil:.2f} | DB: {db:.2f}", fontsize=9.5)
                ax.axis("off")

        plt.tight_layout()
        plot_path_k = os.path.join(plots_dir, f"multiK_{img_name}.png")
        plt.savefig(plot_path_k, dpi=200, bbox_inches='tight')
        plt.close()
        print(f"  Saved multi-K (3x3) comparison grid to {plot_path_k}\n")

    # Save DataFrame metrics to CSV
    df = pd.DataFrame(results)
    csv_path = os.path.join(output_dir, "metrics.csv")
    df.to_csv(csv_path, index=False)
    print(f"Saved complete metric evaluation to {csv_path}")

    # Generate metric summary charts
    generate_summary_charts(df, plots_dir)

def generate_summary_charts(df, plots_dir):
    """Generates comparison bar plots for Silhouette and Davies-Bouldin scores across configurations and K values."""
    plt.figure(figsize=(14, 6))
    avg_df = df.groupby(["Config", "K"])[["SilhouetteScore", "DaviesBouldinIndex", "ExecutionTime_ms"]].mean().reset_index()

    configs_list = avg_df["Config"].unique()
    x = np.arange(len(configs_list))
    width = 0.25

    # 1. Silhouette Score Bar Chart (Higher = Better)
    plt.subplot(1, 2, 1)
    for idx, k_val in enumerate([3, 5, 8]):
        sub = avg_df[avg_df["K"] == k_val]
        y_vals = [sub[sub["Config"] == c]["SilhouetteScore"].values[0] if c in sub["Config"].values else 0 for c in configs_list]
        plt.bar(x + idx * width - width, y_vals, width=width, label=f"K={k_val}", alpha=0.85)

    plt.xticks(x, configs_list, rotation=40, ha="right", fontsize=8.5)
    plt.ylabel("Mean Silhouette Score (Higher = Better)", fontsize=10)
    plt.title("Cluster Cohesion & Separation (Silhouette Score)", fontsize=11, fontweight='bold')
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.5)

    # 2. Davies-Bouldin Index Bar Chart (Lower = Better)
    plt.subplot(1, 2, 2)
    for idx, k_val in enumerate([3, 5, 8]):
        sub = avg_df[avg_df["K"] == k_val]
        y_vals = [sub[sub["Config"] == c]["DaviesBouldinIndex"].values[0] if c in sub["Config"].values else 0 for c in configs_list]
        plt.bar(x + idx * width - width, y_vals, width=width, label=f"K={k_val}", alpha=0.85)

    plt.xticks(x, configs_list, rotation=40, ha="right", fontsize=8.5)
    plt.ylabel("Mean Davies-Bouldin Index (Lower = Better)", fontsize=10)
    plt.title("Cluster Compactness (Davies-Bouldin Index)", fontsize=11, fontweight='bold')
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.5)

    plt.tight_layout()
    summary_plot_path = os.path.join(plots_dir, "metrics_summary.png")
    plt.savefig(summary_plot_path, dpi=200, bbox_inches='tight')
    plt.close()
    print(f"Saved metric summary chart to {summary_plot_path}")

if __name__ == "__main__":
    run_all_experiments()
