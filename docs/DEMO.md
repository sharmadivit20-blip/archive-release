# Demonstration

[Watch the recorded browser walkthrough](demo.mp4). The recording uses the deterministic demo adapter.

1. Start the application in the default mode and open the review desk.
2. Load the complete sample and save the case. Run extraction, then review.
3. Expand **Distribution rights**. Inspect the quoted evidence and original note.
4. Confirm each criterion, record a decision note, and approve. Reload the page and reopen the approved case to inspect its audit trail.
5. Load the held sample and run both stages. The rights note says that permission is pending. Rejection is the available terminal action.

For a browser-level replay, install `playwright==1.62.0` and run `python -m playwright install chromium`. Start the app with a fresh `ARCHIVE_DB` path and run:

```sh
python tests/browser_check.py --screenshot docs/workbench.png
```

Supply `--video /path/to/output` to record and `CHROMIUM_EXECUTABLE` to use an existing Chromium binary.
