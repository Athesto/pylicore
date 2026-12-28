#!/usr/bin/env bash
set -euo pipefail

root="$(pwd)"
work="$root/build/ffmpeg-source"
prefix="$work/prefix"
mkdir -p "$work" "$root/ffmpeg" "$root/dist"
cd "$work"

git init x264
git -C x264 remote add origin https://code.videolan.org/videolan/x264.git
git -C x264 fetch --depth 1 origin b35605ace3ddf7c1a5d67a2eb553f034aef41d55
git -C x264 checkout --detach FETCH_HEAD
git clone --depth 1 --branch n7.1.1 https://github.com/FFmpeg/FFmpeg.git ffmpeg
{
  git -C x264 rev-parse HEAD
  git -C ffmpeg rev-parse HEAD
} > revisions.txt

# Keep the exact source and build instructions with the release.
git -C x264 archive --format=tar.gz --prefix=x264/ -o "$work/x264.tar.gz" HEAD
git -C ffmpeg archive --format=tar.gz --prefix=ffmpeg/ -o "$work/ffmpeg.tar.gz" HEAD
cp "$root/scripts/build-ffmpeg.sh" .
tar -czf "$root/dist/FFmpeg-source.tar.gz" x264.tar.gz ffmpeg.tar.gz revisions.txt build-ffmpeg.sh

cd x264
./configure --prefix="$prefix" --enable-static --disable-cli --disable-opencl
make -j4
make install

cd ../ffmpeg
export PKG_CONFIG_PATH="$prefix/lib/pkgconfig"
./configure --prefix="$prefix" --disable-autodetect --enable-gpl --enable-libx264 \
  --disable-shared --enable-static --disable-ffplay --disable-doc \
  --extra-cflags="-I$prefix/include" --extra-ldflags="-L$prefix/lib -static" \
  --pkg-config-flags=--static
make -j4
cp ffmpeg.exe ffprobe.exe "$root/ffmpeg/"
cp COPYING.GPLv2 "$root/ffmpeg/LICENSE.txt"
