import logging
import sys

def setup_logging():
    # Setup structured logging configuration
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    logger = logging.getLogger("shakti-ai")
    return logger

logger = setup_logging()
