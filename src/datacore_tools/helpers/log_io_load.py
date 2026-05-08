#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Mar 26 15:04:44 2026

@author: tina
"""
import logging
import time
import psutil

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(name)-6s %(levelname)-8s %(message)s",
    datefmt="%m-%d %H:%M",
    filename="castor_requests.log",
    filemode="a",
)
console = logging.StreamHandler()
console.setLevel(logging.DEBUG)
formatter = logging.Formatter("%(name)-6s: %(levelname)-8s %(message)s")
console.setFormatter(formatter)
logging.getLogger("datacore_requests").addHandler(console)


def log_io_load(func):
    """Decorator that logs the I/O load of a function."""

    def wrapper(*args, **kwargs):
        start_time = time.time()

        # Get the PID of the current process
        pid = psutil.Process().pid
        for c in psutil.Process().children(True):
            logger.info(c.pid)

        # Measure I/O load before and after function execution
        io_counters_before = psutil.Process(pid).io_counters()
        result = func(*args, **kwargs)
        io_counters_after = psutil.Process(pid).io_counters()

        # Calculate I/O read and write bytes
        io_read_bytes = (
            io_counters_after.read_bytes - io_counters_before.read_bytes
        )
        io_write_bytes = (
            io_counters_after.write_bytes - io_counters_before.write_bytes
        )

        # Log results
        logger.info(f"Function: {func.__name__}")
        logger.info(f"PID: {pid}")
        logger.info(f"I/O Read Bytes: {io_read_bytes}")
        logger.info(f"I/O Write Bytes: {io_write_bytes}")
        exec_time = time.time() - start_time
        logger.info(f"Execution Time: {exec_time} seconds")
        io_sec_w = io_write_bytes / exec_time
        io_sec_r = io_read_bytes / exec_time
        logger.info(f"I/O Write Bytes/sec: {io_sec_w}")
        logger.info(f"I/O Read Bytes/sec: {io_sec_r}")

        return result

    return wrapper