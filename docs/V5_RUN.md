# Running V5 (Prithvi 300M) from the command line

V5 is the last version in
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

1. Follow the [reproduction guide](REPRODUCE.md) to prepare the OSCD
   data, solar training, validation and test pictures, both fire sites and
   the control. You can skip training the smaller models for the bundle.

2. From the repository root, build the arrays and transfer archives.

       python colab_bundle.py

   On the same machine use `out/colab/bundle` directly as the first
   argument to both commands below. On another machine copy the two
   archives from `out/colab/`, compare their SHA-256 checksums with
   your local copies and extract both into the same directory. Use
   the resulting `bundle` directory. Run your checked-out code.

   The original run used the following archive hashes. New archives
   include the current code and file timestamps, so their hashes differ.

       # a28c853b358a39c113bb8f9d7d83c009f185bccc3b0048159d9ded854c44c0c1
       # c0df9c4363d8b820db08a0e6a9a4078e83cccdeae60714892b3bc168121aba36

3. Use the Python environment from the README on the target machine.
   For NVIDIA hardware install a matching CUDA build of PyTorch and
   torchvision. Check that PyTorch can see the GPU before training.

4. Try the path with the small model first. It takes about 20 minutes on
   four processors and less on a graphics card:

       python colab_v5.py out/colab/bundle out/v5_smoke tiny

   The lines `track_s ALL` and `track_b ALL` should show an F1 for
   `own weights` close to 0.830 and 0.399. Results can vary across machines. If an Apple machine stops on an operation its graphics chip does
   not support, set `PYTORCH_ENABLE_MPS_FALLBACK=1` and run again. That
   moves the one operation to the processors and changes nothing else.

5. The run itself, once:

       python colab_v5.py out/colab/bundle out/v5 300M

   It prints a line after each of the 20 passes on each track, then the
   scores. A track whose log is complete is not trained again, so a run
   that was cut off can be started again with the same command.

6. Compare the new scores in `out/v5/v5_results.json`. Keep the rest of `out/v5/` (two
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
