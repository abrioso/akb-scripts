# mp4checkfix

Checks MP4 audio and video streams with FFmpeg. A remux copies streams without re-encoding and moves the `moov` atom ahead of the media data for progressive playback. It cannot reconstruct missing media or guarantee recovery from corruption.

Requires Python 3 and both `ffmpeg` and `ffprobe` on `PATH`. On Termux, install them with `pkg install python ffmpeg`. No Python packages are required.

```sh
python3 python/mp4checkfix/mp4checkfix.py clip.mp4
python3 python/mp4checkfix/mp4checkfix.py --remux clip.mp4
python3 python/mp4checkfix/mp4checkfix.py --remux --in-place clip.mp4
```

With no file arguments, the script checks MP4 files in the current directory. By default, a failed check only offers a remux in an interactive terminal. `--remux` explicitly requests a remux even for a valid input. The default output is `fixed_<name>.mp4` alongside the source, with no overwrite of an existing output. On filesystems without hardlinks, a failed output copy may leave a partial new file. `--in-place` explicitly opts into replacing the source after the new file passes the audio/video check and its packet counts match the source. A mismatch between indexed samples and readable packets also blocks replacement where the index provides counts. Remuxing preserves QuickTime metadata tags supported by FFmpeg, including location tags; it does not guarantee preservation of every MP4 box. Keep a backup if the source is irreplaceable. Do not modify input files concurrently. The CLI returns nonzero if any file cannot be processed.

To keep the former Termux command name, remove the old symlink only if it still points into your dotfiles clone, then link `~/bin/mp4checkfix.py` to this executable instead.

Run the integration tests from the repository root:

```sh
python3 -m unittest discover -s python/mp4checkfix -v
```
