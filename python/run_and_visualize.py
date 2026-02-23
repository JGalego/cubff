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

"""Run cubff simulation and generate video output."""

import argparse
import os
import subprocess
import sys
import tempfile
import shutil


dir_path = os.path.dirname(os.path.abspath(__file__))
root_path = os.path.abspath(os.path.join(dir_path, ".."))


def main():  # pylint: disable=missing-function-docstring
    parser = argparse.ArgumentParser(
        description='Run cubff simulation and generate video visualization')

    # Simulation parameters
    parser.add_argument('--lang', default='bff_noheads',
                       help='Language to use (default: bff_noheads)')
    parser.add_argument('--epochs', type=int, default=1000,
                       help='Maximum epochs to run (default: 1000)')
    parser.add_argument('--num-programs', type=int,
                       help='Number of programs in the soup')
    parser.add_argument('--seed', type=int,
                       help='Random seed')
    parser.add_argument('--mode', choices=['1d', '2d'], default='2d',
                       help='Visualization mode (default: 2d)')

    # Video output parameters
    parser.add_argument('-o', '--output', required=True,
                       help='Output video file (.gif or .mp4)')
    parser.add_argument('--fps', type=int, default=10,
                       help='Frames per second (default: 10)')
    parser.add_argument('--quality', choices=['low', 'medium', 'high', 'lossless'],
                       default='high',
                       help='MP4 quality (default: high)')

    # Advanced options
    parser.add_argument('--keep-frames', metavar='DIR',
                       help='Keep PPM frames in specified directory')
    parser.add_argument('--extra-args',
                       help='Extra arguments to pass to bin/main (quoted string)')
    parser.add_argument('--disable-output', action='store_true',
                       help='Disable terminal output during simulation')

    args = parser.parse_args()

    main_binary = os.path.join(root_path, 'bin', 'main')
    converter_script = os.path.join(root_path, 'python', 'convert_ppm_to_video.py')

    if not os.path.exists(main_binary):
        print(f"Error: {main_binary} not found. Did you run 'make'?", file=sys.stderr)
        return 1

    if args.keep_frames:
        frames_dir = args.keep_frames
        os.makedirs(frames_dir, exist_ok=True)
        cleanup_frames = False
    else:
        frames_dir = tempfile.mkdtemp(prefix='cubff_frames_')
        cleanup_frames = True

    try:
        # Build simulation command
        draw_flag = '--draw_to_2d' if args.mode == '2d' else '--draw_to_1d'

        cmd = [
            main_binary,
            '--lang', args.lang,
            '--max_epochs', str(args.epochs),
            draw_flag, frames_dir
        ]

        if args.num_programs:
            cmd.extend(['--num', str(args.num_programs)])

        if args.seed is not None:
            cmd.extend(['--seed', str(args.seed)])

        if args.disable_output:
            cmd.append('--disable_output')

        if args.extra_args:
            cmd.extend(args.extra_args.split())

        # Run simulation
        print(f"Running simulation: {' '.join(cmd)}")
        print(f"Frames will be saved to: {frames_dir}")
        print("-" * 60)

        result = subprocess.run(cmd, cwd=root_path, check=False)

        if result.returncode != 0:
            print(f"\nSimulation failed with exit code {result.returncode}", file=sys.stderr)
            return result.returncode

        print("-" * 60)
        print("Simulation complete. Converting to video...")

        # Convert to video
        converter_cmd = [
            sys.executable,
            converter_script,
            frames_dir,
            '-o', args.output,
            '--fps', str(args.fps)
        ]

        if args.output.endswith('.mp4'):
            converter_cmd.extend(['--quality', args.quality])

        result = subprocess.run(converter_cmd, check=False)

        if result.returncode != 0:
            print(f"\nVideo conversion failed with exit code {result.returncode}", file=sys.stderr)
            return result.returncode

        print(f"\nVideo saved to: {args.output}")
        if args.keep_frames:
            print(f"Frames preserved in: {frames_dir}")

        return 0

    finally:
        # Clean up temporary directory if needed
        if cleanup_frames and os.path.exists(frames_dir):
            shutil.rmtree(frames_dir)


if __name__ == '__main__':
    sys.exit(main())
