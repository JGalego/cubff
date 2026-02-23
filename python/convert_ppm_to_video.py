# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Convert a directory of PPM images from cubff simulation to GIF or MP4."""

import argparse
import os
import re
import subprocess
import sys


def find_ppm_files(directory):  # pylint: disable=missing-function-docstring
    ppm_files = []
    pattern = re.compile(r'(\d+)\.ppm$')

    for filename in os.listdir(directory):
        match = pattern.search(filename)
        if match:
            epoch = int(match.group(1))
            filepath = os.path.join(directory, filename)
            ppm_files.append((epoch, filepath))

    # Sort by epoch
    ppm_files.sort(key=lambda x: x[0])
    return [filepath for _, filepath in ppm_files]


def convert_to_gif(ppm_files, output_path, fps=10, max_colors=256):  # pylint: disable=missing-function-docstring
    try:
        from PIL import Image  # pylint: disable=import-outside-toplevel
    except ImportError:
        print("Error: Pillow is required for GIF conversion.", file=sys.stderr)
        print("Install with: pip install Pillow", file=sys.stderr)
        return False

    if not ppm_files:
        print("Error: No PPM files found.", file=sys.stderr)
        return False

    print(f"Loading {len(ppm_files)} frames...")

    # Load all images
    images = []
    for i, filepath in enumerate(ppm_files):
        if i % 100 == 0:
            print(f"  Loading frame {i}/{len(ppm_files)}...", end='\r')
        img = Image.open(filepath)
        # Convert to P mode (palette) to reduce GIF size if needed
        if max_colors < 256:
            img = img.convert('P', palette=Image.Palette.ADAPTIVE, colors=max_colors)
        images.append(img)

    print(f"\nSaving GIF to {output_path}...")

    # Calculate duration in milliseconds
    duration = int(1000 / fps)

    # Save as animated GIF
    images[0].save(
        output_path,
        save_all=True,
        append_images=images[1:],
        duration=duration,
        loop=0,
        optimize=False
    )

    print(f"Created GIF: {output_path}")
    return True


def convert_to_mp4(ppm_dir, output_path, fps=30, quality='high'):  # pylint: disable=missing-function-docstring
    # Check if ffmpeg is available
    try:
        subprocess.run(['ffmpeg', '-version'],
                      stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL,
                      check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("Error: ffmpeg is required for MP4 conversion.", file=sys.stderr)
        print("Install with: sudo apt install ffmpeg", file=sys.stderr)
        return False

    # Quality presets
    quality_settings = {
        'low': ['-crf', '28'],
        'medium': ['-crf', '23'],
        'high': ['-crf', '18'],
        'lossless': ['-crf', '0']
    }

    crf_args = quality_settings.get(quality, quality_settings['high'])

    # ffmpeg command to convert PPM sequence to MP4
    # Pattern: looks for files like 000000000001.ppm, 000000000002.ppm, etc.
    cmd = [
        'ffmpeg',
        '-y',  # Overwrite output file
        '-framerate', str(fps),
        '-pattern_type', 'glob',
        '-i', os.path.join(ppm_dir, '*.ppm'),
        '-c:v', 'libx264',
        '-pix_fmt', 'yuv420p',
        *crf_args,
        '-preset', 'medium',
        output_path
    ]

    print(f"Converting to MP4 with ffmpeg (quality: {quality}, fps: {fps})...")

    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(f"Created MP4: {output_path}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error running ffmpeg: {e}", file=sys.stderr)
        if e.stderr:
            print(e.stderr, file=sys.stderr)
        return False


def main():  # pylint: disable=missing-function-docstring
    parser = argparse.ArgumentParser(
        description='Convert cubff PPM image sequence to GIF or MP4')

    parser.add_argument('input_dir',
                       help='Directory containing PPM files')
    parser.add_argument('-o', '--output',
                       help='Output file (format determined by extension: .gif or .mp4)')
    parser.add_argument('--gif',
                       help='Output GIF file path')
    parser.add_argument('--mp4',
                       help='Output MP4 file path')
    parser.add_argument('--fps', type=int, default=10,
                       help='Frames per second (default: 10 for GIF, 30 for MP4)')
    parser.add_argument('--fps-gif', type=int,
                       help='Frames per second for GIF (overrides --fps)')
    parser.add_argument('--fps-mp4', type=int,
                       help='Frames per second for MP4 (overrides --fps)')
    parser.add_argument('--quality', choices=['low', 'medium', 'high', 'lossless'],
                       default='high',
                       help='MP4 quality preset (default: high)')
    parser.add_argument('--max-colors', type=int, default=256,
                       help='Maximum colors for GIF (default: 256)')

    args = parser.parse_args()

    # Validate input directory
    if not os.path.isdir(args.input_dir):
        print(f"Error: {args.input_dir} is not a directory", file=sys.stderr)
        return 1

    # Determine what to create
    create_gif = args.gif or (args.output and args.output.endswith('.gif'))
    create_mp4 = args.mp4 or (args.output and args.output.endswith('.mp4'))

    if not create_gif and not create_mp4:
        print("Error: Specify output format with -o, --gif, or --mp4", file=sys.stderr)
        parser.print_help()
        return 1

    # Get output paths
    gif_path = args.gif or (args.output if args.output and args.output.endswith('.gif') else None)
    mp4_path = args.mp4 or (args.output if args.output and args.output.endswith('.mp4') else None)

    # Get FPS settings
    gif_fps = args.fps_gif if args.fps_gif else args.fps
    mp4_fps = args.fps_mp4 if args.fps_mp4 else (30 if args.fps == 10 else args.fps)

    success = True

    # Create GIF
    if create_gif:
        ppm_files = find_ppm_files(args.input_dir)
        if not ppm_files:
            print(f"Error: No PPM files found in {args.input_dir}", file=sys.stderr)
            return 1
        print(f"Found {len(ppm_files)} PPM files")
        success = convert_to_gif(ppm_files, gif_path, gif_fps, args.max_colors) and success

    # Create MP4
    if create_mp4:
        success = convert_to_mp4(args.input_dir, mp4_path, mp4_fps, args.quality) and success

    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())
