"""DZ backend package marker.

This file prevents the legacy sibling ``bot.py`` module from shadowing the
``bot`` package when Docker starts FastAPI from ``/app/bot``.
"""
