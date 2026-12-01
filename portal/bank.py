"""Bank portal (Milestone 5)."""
from __future__ import annotations
import streamlit as st
from core.analytics import bank_home
from core.transaction_engine import list_transactions
from components.cards import show_transactions


def render(actor):
    st.title("Bank Investigation Portal")
    st.json(bank_home(actor))
    rows = list_transactions(actor, limit=30)
    show_transactions(rows, reveal_truth=True)
