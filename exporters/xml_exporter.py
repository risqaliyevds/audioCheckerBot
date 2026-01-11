"""XML exporter for audio analysis results."""

import logging
from pathlib import Path
from typing import List
from xml.etree import ElementTree as ET
from xml.dom import minidom

from audio_analysis.validation import AudioAnalysisResult
from audio_analysis.analyzer import DatasetStatistics

logger = logging.getLogger(__name__)


def export_to_xml(
    results: List[AudioAnalysisResult],
    statistics: DatasetStatistics,
    output_path: Path,
    folder_name: str = "dataset",
) -> Path:
    """
    Export analysis results to XML file.

    Args:
        results: List of per-audio analysis results
        statistics: Dataset-level statistics
        output_path: Path for output XML file
        folder_name: Name of the analyzed folder

    Returns:
        Path to the created XML file
    """
    # Create root element
    root = ET.Element("audio_analysis")
    root.set("folder", folder_name)

    # Add summary section
    summary = ET.SubElement(root, "summary")
    stats_dict = statistics.to_dict()
    for key, value in stats_dict.items():
        elem = ET.SubElement(summary, key)
        elem.text = str(value)

    # Add audio files section
    audio_files = ET.SubElement(root, "audio_files")
    audio_files.set("count", str(len(results)))

    for result in results:
        audio = ET.SubElement(audio_files, "audio")

        # Add all fields
        result_dict = result.to_dict()
        for key, value in result_dict.items():
            elem = ET.SubElement(audio, key)
            if isinstance(value, bool):
                elem.text = "true" if value else "false"
            else:
                elem.text = str(value)

    # Pretty print
    xml_string = ET.tostring(root, encoding="unicode")
    pretty_xml = minidom.parseString(xml_string).toprettyxml(indent="  ")

    # Remove extra blank lines
    lines = [line for line in pretty_xml.split("\n") if line.strip()]
    pretty_xml = "\n".join(lines)

    # Write to file
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(pretty_xml, encoding="utf-8")

    logger.info(f"XML exported to: {output_path}")
    return output_path
