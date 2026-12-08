"""Detectors: rules baseline (Day 0), ONNX guard model (Day 7), canary checks."""

from agentshield.detect.base import Detector, ScanResult, Source
from agentshield.detect.canary import find_canaries
from agentshield.detect.rules import RulesDetector

__all__ = ["Detector", "RulesDetector", "ScanResult", "Source", "find_canaries"]
