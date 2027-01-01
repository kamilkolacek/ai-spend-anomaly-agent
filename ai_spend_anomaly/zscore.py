"""A second opinion for the spike detector: a robust z-score.

The rules in detect.py decide what gets flagged. This module only says whether the statistics
agree, so a reviewer sees both. A robust z-score uses the median and the median absolute
deviation (MAD) instead of the mean and standard deviation, so one earlier spike in the window
doesn't hide the next one:

    z = (today - median of the prior days) / (1.4826 x MAD of the prior days)

1.4826 scales the MAD so that z reads like an ordinary z-score on normal data. A z of 3.5 or
more is the usual cut-off for "this is unusual".
"""
import statistics


def robust_z(value, history):
    """The robust z-score of value against a list of earlier values, or None if the history is flat."""
    if len(history) < 2:
        return None
    med = statistics.median(history)
    mad = statistics.median(abs(x - med) for x in history)
    if mad == 0:
        return None
    return (value - med) / (1.4826 * mad)
