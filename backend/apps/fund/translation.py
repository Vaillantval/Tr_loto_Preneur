from modeltranslation.translator import TranslationOptions, register

from .models import FundCall, ScoringCriterion, Story


@register(FundCall)
class FundCallTranslation(TranslationOptions):
    fields = ("title", "description")


@register(Story)
class StoryTranslation(TranslationOptions):
    fields = ("title", "body")


@register(ScoringCriterion)
class ScoringCriterionTranslation(TranslationOptions):
    fields = ("label",)
