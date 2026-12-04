"""Contexte de requête (IP, navigateur, utilisateur) accessible depuis le service d'audit."""

from contextvars import ContextVar

current_request = ContextVar("current_request", default=None)
