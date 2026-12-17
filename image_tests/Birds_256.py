from pathlib import Path
import argparse
import numpy as np
from PIL import Image
import matplotlib.pyplot as plt


# ==========================================
# STEP 1: PROJECT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

WIDTH = 256
HEIGHT = 256
CHANNELS = 3

BITS_PER_PIXEL = 8
WORD_WIDTH = WIDTH * BITS_PER_PIXEL

NOISE_FRACTION = 0.05
SEED = 42

MIF_NAMES = (
    "ROMmemR.mif",
    "ROMmemG.mif",
    "ROMmemB.mif"
)


# ==========================================
# STEP 2: ADD SALT & PEPPER NOISE
# ==========================================

def add_salt_and_pepper(rgb):

    rng = np.random.default_rng(SEED)

    # Copy original image
    noisy = rgb.copy()

    # Calculate number of noisy pixels
    total_pixels = HEIGHT * WIDTH

    count = round(
        total_pixels * NOISE_FRACTION
    )

    # Select random pixels without repetition
    chosen = rng.choice(
        total_pixels,
        size=count,
        replace=False
    )

    # Flatten image into RGB pixels
    flat = noisy.reshape(-1, CHANNELS)

    # Divide between Salt and Pepper
    salt_count = count // 2
    pepper_count = count - salt_count

    # Salt - white pixels
    flat[chosen[:salt_count]] = 255

    # Pepper - black pixels
    flat[chosen[salt_count:]] = 0

    return noisy, salt_count, pepper_count


# ==========================================
# STEP 3: CONVERT RAW IMAGE TO MIF
# ==========================================

def raw_to_mif(raw_path, mif_dir):

    # Read RAW binary file
    raw = np.fromfile(
        raw_path,
        dtype=np.uint8
    )

    expected_size = HEIGHT * WIDTH * CHANNELS

    # Validate RAW file size
    if raw.size != expected_size:

        raise ValueError(
            f"Expected {expected_size} RAW bytes, "
            f"found {raw.size}"
        )

    # Reconstruct RGB image
    rgb = raw.reshape(
        HEIGHT,
        WIDTH,
        CHANNELS
    )

    # Create MIF directory
    mif_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # Generate one MIF file per color
    for channel, name in enumerate(MIF_NAMES):

        path = mif_dir / name

        with path.open(
                "w",
                encoding="ascii",
                newline="\n"
        ) as file:

            # MIF header
            file.write(
                f"WIDTH={WORD_WIDTH};\n"
                f"DEPTH={HEIGHT};\n"
                "ADDRESS_RADIX=BIN;\n"
                "DATA_RADIX=BIN;\n"
                "CONTENT BEGIN\n"
            )

            # Generate memory contents
            for row in range(HEIGHT):

                # Convert 256 pixels to 2048 bits
                word = "".join(
                    f"{int(pixel):08b}"
                    for pixel in rgb[row, :, channel]
                )

                # Write address and data
                file.write(
                    f"    {row:08b} : {word};\n"
                )

            file.write("END;\n")

        # Verify MIF file
        verify_mif(
            path,
            rgb[:, :, channel]
        )

        print("MIF created successfully:", path)


# ==========================================
# STEP 4: VERIFY MIF FILES
# ==========================================

def verify_mif(path, expected_channel):

    rows = []

    # Read MIF file
    lines = path.read_text(
        encoding="ascii"
    ).splitlines()

    for line in lines:

        if ":" not in line:
            continue

        address, word = (
            line.strip()
            .removesuffix(";")
            .split(":", 1)
        )

        address = address.strip()
        word = word.strip()

        # Validate address and data widths
        if len(address) != 8:

            raise ValueError(
                f"Incorrect address width in {path}"
            )

        if len(word) != WORD_WIDTH:

            raise ValueError(
                f"Incorrect data width in {path}"
            )

        # Validate address order
        if int(address, 2) != len(rows):

            raise ValueError(
                f"Incorrect address order in {path}"
            )

        # Convert binary data back to pixels
        row_pixels = [
            int(word[i:i + 8], 2)
            for i in range(0, WORD_WIDTH, 8)
        ]

        rows.append(row_pixels)

    # Reconstruct color channel
    actual_channel = np.asarray(
        rows,
        dtype=np.uint8
    )

    # Compare with original RAW data
    if actual_channel.shape != (
            HEIGHT,
            WIDTH
    ):

        raise ValueError(
            f"Incorrect image dimensions in {path}"
        )

    if not np.array_equal(
            actual_channel,
            expected_channel
    ):

        raise ValueError(
            f"MIF data mismatch in {path}"
        )

    print("MIF verification passed:", path.name)


# ==========================================
# STEP 5: PREPARE INPUT IMAGE
# ==========================================

def prepare_image(
        image_path,
        output_dir,
        display=True
):

    # Load original RGB image
    with Image.open(image_path) as image:

        rgb = np.array(
            image.convert("RGB"),
            dtype=np.uint8
        )

    # Validate image dimensions
    if rgb.shape != (
            HEIGHT,
            WIDTH,
            CHANNELS
    ):

        raise ValueError(
            f"Expected 256x256 RGB image, "
            f"received {rgb.shape}"
        )

    print("Image loaded successfully")
    print("Image size:", WIDTH, "x", HEIGHT)
    print("Array shape:", rgb.shape)
    print("Data type:", rgb.dtype)

    # Create output directory
    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    stem = image_path.stem

    # Add 5% Salt & Pepper noise
    noisy, salt, pepper = (
        add_salt_and_pepper(rgb)
    )

    # Define output paths
    original_bmp = (
        output_dir / f"{stem}_original.bmp"
    )

    noisy_bmp = (
        output_dir / f"{stem}_noisy.bmp"
    )

    noisy_png = (
        output_dir / f"{stem}_noisy.png"
    )

    raw_path = (
        output_dir / f"{stem}_noisy.raw"
    )

    # Save original image as BITMAP
    Image.fromarray(rgb).save(original_bmp)

    # Save noisy image as BITMAP
    Image.fromarray(noisy).save(noisy_bmp)

    # Save noisy image as PNG
    Image.fromarray(noisy).save(noisy_png)

    # Save interleaved RGB RAW file
    noisy.tofile(raw_path)

    # Count pixels that actually changed
    changed = np.count_nonzero(
        np.any(rgb != noisy, axis=2)
    )

    # Print experiment information
    print("\n----- NOISE INFORMATION -----")

    print(
        "Noise percentage:",
        NOISE_FRACTION * 100,
        "%"
    )

    print("Total pixels:", HEIGHT * WIDTH)
    print("Selected noise pixels:", salt + pepper)
    print("Salt pixels:", salt)
    print("Pepper pixels:", pepper)
    print("Actually changed pixels:", changed)

    print(
        "RAW file size:",
        raw_path.stat().st_size,
        "bytes"
    )

    print("Output directory:", output_dir)

    # Generate MIF files directly from RAW
    print("\n----- GENERATING MIF FILES -----")

    raw_to_mif(
        raw_path,
        output_dir / "mif"
    )

    # Display results
    if display:

        fig, axes = plt.subplots(
            1,
            2,
            figsize=(10, 5)
        )

        axes[0].imshow(rgb)

        axes[0].set_title(
            "Original RGB Image"
        )

        axes[1].imshow(noisy)

        axes[1].set_title(
            "Salt & Pepper Noise - 5%"
        )

        for ax in axes:
            ax.axis("off")

        fig.tight_layout()

        plt.show()


# ==========================================
# STEP 6: MAIN PROGRAM
# ==========================================

def main():

    parser = argparse.ArgumentParser()

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "--image",
        type=Path,
        default=None
    )

    group.add_argument(
        "--raw",
        type=Path,
        default=None
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None
    )

    parser.add_argument(
        "--no-display",
        action="store_true"
    )

    args = parser.parse_args()

    if args.raw is not None:

        raw_path = args.raw.resolve()

        mif_dir = (
            args.output_dir
            or raw_path.parent / "mif"
        )

        raw_to_mif(raw_path, mif_dir)

    else:

        image_path = (
            args.image
            or BASE_DIR / "Birds_256.png"
        ).resolve()

        output_dir = (
            args.output_dir
            or BASE_DIR / "output" / image_path.stem
        )

        prepare_image(
            image_path,
            output_dir,
            display=not args.no_display
        )


if __name__ == "__main__":

    main()