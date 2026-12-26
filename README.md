# Evangelion: Girlfriend of Steel 2nd Portable (PSP) – Traduction française

Patch de traduction française, non officiel et gratuit, pour *Shinseiki Evangelion: Koutetsu no Girlfriend 2nd Portable* (PSP, `ULJM-05477`). Il est prévu pour la PSP, la PS Vita avec Adrenaline et PPSSPP.

**Version 0.9, bêta** : tout le jeu est traduit, mais il n'a été testé que par extraits dans PPSSPP. Il n'a encore été essayé ni sur console, ni du début à la fin. Si vous voyez un défaut, signalez-le.

| | |
|---|---|
| ![Écran-titre, menu en français](docs/captures/titre.png) | ![Carton « Chapitre 1 : La belle vie au collège »](docs/captures/chapitre-1.png) |
| ![Les cinq pilotes en salle d'attente. Toji : « C'que c'est long, d'attendre... »](docs/captures/pilotes.png) | ![Exploration : Regarder, Parler, Aller](docs/captures/exploration.png) |
| ![L'Eva-01 au combat : « Ouah ! Je le tiens ! »](docs/captures/combat-eva-01.png) | ![L'Eva-00 au fusil. Misato : « Tirez avant qu'ils ripostent ! »](docs/captures/combat-eva-00.png) |

*Captures faites dans PPSSPP. Images du jeu © GAINAX, CYBERFRONT.*

## Ce qui est traduit
- Toutes les répliques, traduites depuis le texte japonais.
- Les menus, les choix, les lieux, les messages système, les titres de chapitres, les cartons et le générique.
- Croix pour valider, rond pour annuler.

Les voix restent en japonais. Ne sont pas traduits : le plan des transports, les textes peints dans les décors, deux pages du générique et les noms de l'équipe. Quelques noms de personnages écrits dans des images restent en lettres latines, dans l'ordre japonais.

## Installation
**Aucune ISO n'est fournie.** Il faut votre propre copie du jeu japonais, non modifiée.

1. Vérifiez votre ISO : elle doit faire 407 568 384 octets, avec le CRC32 `D4AA9284`. 7-Zip l'affiche avec un clic droit, « CRC SHA ».
2. Téléchargez le fichier `.xdelta` dans les [Releases](../../releases).
3. Appliquez-le avec [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher) : choisissez l'ISO japonaise, puis le patch. Gardez une copie de l'ISO d'origine.

   Ou en ligne de commande, avec xdelta3 :
   ```
   xdelta3 -d -B 420000000 -s "jeu-japonais.iso" evangelion-gos2-fr-v0.9.xdelta "Evangelion - Girlfriend of Steel 2nd (Francais).iso"
   ```
4. Vérifiez le résultat : CRC32 `031547CD`.
5. Copiez la nouvelle ISO :
   - **PS Vita** (avec Adrenaline) : dans `ux0:/pspemu/ISO/` ;
   - **PSP** (avec un custom firmware) : dans le dossier `ISO` de la Memory Stick ;
   - **PPSSPP** : ouvrez simplement le fichier.

Le patch s'applique sur le jeu japonais, **pas** sur une ISO déjà traduite en anglais. Le « V.1.02 » de l'écran-titre est le numéro du patch anglais qui sert de base.

## Signaler une erreur
Ouvrez une [issue](../../issues) avec la phrase affichée à l'écran : elle suffit à retrouver la ligne.

## Crédits
Cette traduction est construite à partir du **patch anglais 1.02 de jjjewel, Binaryfail et Mugi** :
- **jjjewel** : traduction anglaise ;
- **Binaryfail** : technique ;
- **Mugi** : graphismes, technique.

Leur travail est ici : [tehmugi/patches_release](https://github.com/tehmugi/patches_release). Notre version reprend leurs modifications du programme et plusieurs de leurs images : le logo de l'écran-titre et les noms écrits dans les scènes. Nos menus sont redessinés à partir des leurs. Le texte français est traduit du japonais, avec l'aide d'une IA (Claude).

Dix illustrations gardent la version du jeu japonais, sans la modification apportée par le patch anglais.

Police : Noto Serif JP, sous licence SIL Open Font License (voir `police/`).

## Le premier jeu
*Girlfriend of Steel* est aussi traduit : [evangelion-girlfriend-of-steel-psp-fr](https://github.com/codingt0m/evangelion-girlfriend-of-steel-psp-fr).

## Pour les curieux
- `texte/` : les répliques françaises ;
- `docs/` : glossaire, guide de style et notes techniques ;
- `outils/` : les scripts qui fabriquent la version française (voir [docs/technique.md](docs/technique.md)).

## Avertissement
Projet de fans, sans lien avec les ayants droit d'Evangelion ni avec les éditeurs du jeu. Ce patch est gratuit et ne doit pas être vendu. Merci de ne pas distribuer d'ISO déjà patchée.
