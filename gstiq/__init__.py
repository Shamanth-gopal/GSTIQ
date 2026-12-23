"""GSTIQ — Intelligent GST Reconciliation.

Reconciles a GST-portal GSTR-2B workbook with a purchase register, then screens
each document for ITC (availability, Section 17(5), RCM, composition, time limit).
Matching and ITC decisions are separate outputs: a matched document is not
automatically eligible for ITC.
"""
__version__ = "0.4.3"
RULE_VERSION = "2026.12-r2"
