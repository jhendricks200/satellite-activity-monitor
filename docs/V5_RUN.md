# Running V5 (Prithvi 300M) from the command line

For whoever runs it, a person or a coding agent. V5 is the last version in
`docs/M4_COMPARISON_PROTOCOL.md`: the 300 million weight Prithvi-EO-2.0
model, fine-tuned with the same pictures, labels and training loop as the
two smaller versions. The run produces one file, `v5_results.json`. That
file is the deliverable.

## What the machine needs

- A graphics card. The code uses an NVIDIA card if there is one, otherwise
  the graphics chip in an Apple computer, otherwise processors only.
- Memory: one training step peaked at 11.2 GB when measured on processors.
  An NVIDIA card with 16 GB should be enough. An Apple computer should have
  at least 24 GB. Both figures are estimates.
- On processors only it still runs, but slowly: 20 seconds a step on four
  cores, which is more than five hours for each of the two tracks.
- About 6 GB of free disk and an internet connection for the model's
  weights (1.3 GB from Hugging Face, fetched by the code).

The NVIDIA and processor paths were run before this was written. The Apple
graphics path was written without a machine to try it on, so do step 4.

## Steps

1. Use the code on the branch of pull request 3:

       git fetch origin && git checkout claude/m3-site && git pull

2. Put `fcm_v5_bundle_1.zip` and `fcm_v5_bundle_2.zip` beside the repository
   and check they are the files that were made for this run:

       shasum -a 256 ../fcm_v5_bundle_1.zip ../fcm_v5_bundle_2.zip
       # a28c853b358a39c113bb8f9d7d83c009f185bccc3b0048159d9ded854c44c0c1
       # c0df9c4363d8b820db08a0e6a9a4078e83cccdeae60714892b3bc168121aba36

   Unpack both into one folder with Python, because the zips use bzip2 and
   some unzip programs cannot read that:

       python -c "import sys, zipfile; [zipfile.ZipFile(z).extractall('../v5_bundle') for z in sys.argv[1:]]" ../fcm_v5_bundle_1.zip ../fcm_v5_bundle_2.zip

   Only `../v5_bundle/bundle/` is used. The code files inside the zips are a
   copy for Colab. Run the code in this repository.

3. Install what the run needs, in a fresh environment:

       python -m venv ../v5_env && source ../v5_env/bin/activate
       pip install torch numpy timm einops rasterio

4. Try the path with the small model first. It takes about 20 minutes on
   four processors and less on a graphics card:

       python colab_v5.py ../v5_bundle/bundle out/v5_smoke tiny

   The lines `track_s ALL` and `track_b ALL` should show an F1 for
   `own weights` close to 0.830 and 0.399. On processors they are exactly
   those. If an Apple machine stops on an operation its graphics chip does
   not support, set `PYTORCH_ENABLE_MPS_FALLBACK=1` and run again. That
   moves the one operation to the processors and changes nothing else.

5. The run itself, once:

       python colab_v5.py ../v5_bundle/bundle out/v5 300M

   It prints a line after each of the 20 passes on each track, then the
   scores. A track whose log is complete is not trained again, so a run
   that was cut off can be started again with the same command.

6. Hand back `out/v5/v5_results.json`. Keep the rest of `out/v5/` (two
   weights files of about 1.2 GB, two training logs, the flag maps).

## What must not change

The protocol was fixed before any test site was opened, and this run is
reported whatever it scores.

- Do not change the number of passes, the batch size, the learning rates,
  the threshold procedure, the pictures or the labels.
- If it runs out of memory, stop and report the message. A smaller batch
  would be a different recipe.
- Run the 300M size once. Do not run it again to get a better number.
- Do not edit `docs/M4_COMPARISON_PROTOCOL.md`, `RESULTS.md` or the scoring
  code as part of the run. The result is written up after it comes back.
- `out/v5/` is not committed. The weights are too large for the
  repository.
