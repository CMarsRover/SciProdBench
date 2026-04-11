"""允许 python -m sft_pipeline.module01_confidence_engine 直接运行。"""

import sys

from .cli import main

sys.exit(main())
