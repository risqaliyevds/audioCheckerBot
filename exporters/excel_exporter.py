"""Excel exporter for audio analysis results."""

import logging
from pathlib import Path
from typing import List

import pandas as pd

from audio_analysis.validation import AudioAnalysisResult
from audio_analysis.analyzer import DatasetStatistics

logger = logging.getLogger(__name__)


def export_to_excel(
    results: List[AudioAnalysisResult],
    statistics: DatasetStatistics,
    output_path: Path,
    folder_name: str = "dataset",
) -> Path:
    """
    Export analysis results to Excel file with two sheets.

    Sheet 1: Per-audio metadata table
    Sheet 2: Dataset-level summary statistics

    Args:
        results: List of per-audio analysis results
        statistics: Dataset-level statistics
        output_path: Path for output Excel file
        folder_name: Name of the analyzed folder

    Returns:
        Path to the created Excel file
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Create per-audio DataFrame
    audio_data = [result.to_dict() for result in results]
    df_audio = pd.DataFrame(audio_data)

    # Rename columns for better readability
    column_renames = {
        "file_name": "File Name",
        "relative_path": "Path",
        "duration_seconds": "Duration (s)",
        "speech_duration_seconds": "Speech Duration (s)",
        "silence_duration_seconds": "Silence Duration (s)",
        "silence_percentage": "Silence %",
        "sample_rate": "Sample Rate (Hz)",
        "channels": "Channels",
        "channel_type": "Channel Type",
        "sample_rate_category": "Sample Rate Category",
        "is_valid": "Valid",
        "invalid_reasons": "Invalid Reasons",
    }
    df_audio = df_audio.rename(columns=column_renames)

    # Create summary DataFrame
    stats_dict = statistics.to_dict()
    summary_data = {
        "Metric": [
            "Analyzed Folder",
            "Total Files",
            "Valid Files",
            "Invalid Files",
            "Files with Low Speech (<50%)",
            "Sample Rate <8kHz",
            "Sample Rate 8kHz",
            "Sample Rate 16kHz",
            "Sample Rate >16kHz",
            "Mono Files",
            "Stereo Files",
            "Total Duration (hours)",
            "Speech Duration (hours)",
            "Speech-to-Total Ratio",
        ],
        "Value": [
            folder_name,
            stats_dict["total_files"],
            stats_dict["valid_files"],
            stats_dict["invalid_files"],
            stats_dict["files_with_low_speech"],
            stats_dict["sample_rate_below_8k"],
            stats_dict["sample_rate_8k"],
            stats_dict["sample_rate_16k"],
            stats_dict["sample_rate_above_16k"],
            stats_dict["mono_files"],
            stats_dict["stereo_files"],
            stats_dict["total_duration_hours"],
            stats_dict["total_speech_duration_hours"],
            f"{stats_dict['speech_to_total_ratio']:.2%}",
        ],
    }
    df_summary = pd.DataFrame(summary_data)

    # Write to Excel with multiple sheets
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df_audio.to_excel(writer, sheet_name="Audio Details", index=False)
        df_summary.to_excel(writer, sheet_name="Summary", index=False)

        # Auto-adjust column widths for audio details
        worksheet = writer.sheets["Audio Details"]
        for idx, col in enumerate(df_audio.columns):
            max_length = max(
                df_audio[col].astype(str).map(len).max(),
                len(col)
            ) + 2
            worksheet.column_dimensions[chr(65 + idx)].width = min(max_length, 50)

        # Auto-adjust column widths for summary
        worksheet = writer.sheets["Summary"]
        worksheet.column_dimensions["A"].width = 30
        worksheet.column_dimensions["B"].width = 20

    logger.info(f"Excel exported to: {output_path}")
    return output_path
