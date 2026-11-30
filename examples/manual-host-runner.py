"""Run inside an Owner-started Kaggle notebook or Modal container, never on the local dispatcher.

No pip install, model download, provider API or credential lookup. Set paths to pre-reviewed local
assets and the installed engine Python, then invoke manually. Dry-run is the default. See GPU_READINESS.
"""

from voice_studio.portable_inference import main

if __name__ == "__main__":
    main()
