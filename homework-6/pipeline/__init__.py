"""Transaction processing pipeline package.

Stages communicate only through JSON files under ``shared/``; nothing in this
package imports a web or MCP dependency, so every stage stays testable with the
standard library alone.
"""
