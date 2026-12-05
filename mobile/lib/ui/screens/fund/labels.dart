import 'package:material_ui/material_ui.dart';

import '../../format.dart';

const sectors = [
  'agriculture',
  'agrifood',
  'trade',
  'crafts',
  'services',
  'tech',
  'tourism',
  'energy',
  'education',
  'other',
];

const documentKinds = ['id', 'business_plan', 'budget', 'photo', 'other'];

String sectorLabel(BuildContext context, String code) {
  final l = context.l10n;
  return switch (code) {
    'agriculture' => l.sectorAgriculture,
    'agrifood' => l.sectorAgrifood,
    'trade' => l.sectorTrade,
    'crafts' => l.sectorCrafts,
    'services' => l.sectorServices,
    'tech' => l.sectorTech,
    'tourism' => l.sectorTourism,
    'energy' => l.sectorEnergy,
    'education' => l.sectorEducation,
    _ => l.sectorOther,
  };
}

String documentLabel(BuildContext context, String kind) {
  final l = context.l10n;
  return switch (kind) {
    'id' => l.docId,
    'business_plan' => l.docBusinessPlan,
    'budget' => l.docBudget,
    'photo' => l.docPhoto,
    _ => l.docOther,
  };
}

/// Rendu simple du Markdown des récits (titres, gras, listes) en texte lisible.
String plainMarkdown(String text) => text
    .replaceAll(RegExp(r'^#{1,6}\s*', multiLine: true), '')
    .replaceAllMapped(RegExp(r'\*\*(.+?)\*\*'), (m) => m[1]!)
    .replaceAllMapped(RegExp(r'(?<!\*)\*(?!\*)(.+?)\*'), (m) => m[1]!)
    .replaceAllMapped(RegExp(r'\[(.+?)\]\((.+?)\)'), (m) => m[1]!)
    .replaceAll(RegExp(r'^\s*[-*]\s+', multiLine: true), '• ');
