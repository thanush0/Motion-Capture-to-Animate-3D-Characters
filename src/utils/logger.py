"""
Logging utilities for the motion capture system.
"""

import logging
import sys
from typing import Optional
from datetime import datetime
from pathlib import Path


class ColoredFormatter(logging.Formatter):
    """Custom formatter with colors for terminal output."""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Magenta
        'RESET': '\033[0m'        # Reset
    }
    
    def format(self, record):
        # Add color to level name
        levelname = record.levelname
        if levelname in self.COLORS:
            record.levelname = f"{self.COLORS[levelname]}{levelname}{self.COLORS['RESET']}"
        
        return super().format(record)


def setup_logger(name: str = "motion_capture", 
                log_file: Optional[str] = None,
                level: str = "INFO",
                console: bool = True) -> logging.Logger:
    """
    Set up logger with file and console handlers.
    
    Args:
        name: Logger name
        log_file: Log file path (optional)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        console: Enable console output
    
    Returns:
        Configured logger
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    colored_formatter = ColoredFormatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(colored_formatter)
        logger.addHandler(console_handler)
    
    # File handler
    if log_file:
        # Ensure log directory exists
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


def create_timestamped_logger(name: str = "motion_capture",
                              log_dir: str = "logs",
                              level: str = "INFO") -> logging.Logger:
    """
    Create logger with timestamped log file.
    
    Args:
        name: Logger name
        log_dir: Log directory
        level: Logging level
    
    Returns:
        Configured logger
    """
    # Create log directory
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    
    # Create timestamped log file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = f"{log_dir}/{name}_{timestamp}.log"
    
    return setup_logger(name, log_file, level)


class PerformanceLogger:
    """Logger for performance metrics."""
    
    def __init__(self, logger: logging.Logger):
        """
        Initialize performance logger.
        
        Args:
            logger: Base logger
        """
        self.logger = logger
        self.metrics = {}
    
    def log_fps(self, fps: float) -> None:
        """Log FPS metric."""
        self.logger.debug(f"FPS: {fps:.2f}")
        self.metrics['fps'] = fps
    
    def log_latency(self, latency_ms: float) -> None:
        """Log latency metric."""
        self.logger.debug(f"Latency: {latency_ms:.2f} ms")
        self.metrics['latency_ms'] = latency_ms
    
    def log_processing_time(self, stage: str, time_ms: float) -> None:
        """Log processing time for a stage."""
        self.logger.debug(f"{stage} processing time: {time_ms:.2f} ms")
        if 'processing_times' not in self.metrics:
            self.metrics['processing_times'] = {}
        self.metrics['processing_times'][stage] = time_ms
    
    def get_metrics(self) -> dict:
        """Get all logged metrics."""
        return self.metrics.copy()
    
    def reset_metrics(self) -> None:
        """Reset all metrics."""
        self.metrics.clear()
