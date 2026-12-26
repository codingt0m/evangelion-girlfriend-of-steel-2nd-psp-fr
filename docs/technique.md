# Notes techniques

Contrairement au premier jeu, les répliques sont du **vrai texte**.

## Refaire la version française
Il faut Windows (les menus utilisent des polices de Windows et d'Office, avec un remplacement si elles manquent), Python 3 et `pip install pillow numpy`.

1. Mettre dans `original/` :
   - `ULJM-05477.iso` : le jeu japonais (CRC32 `D4AA9284`) ;
   - `gfos.II.eng.v1.02.iso` : le même, après le [patch anglais 1.02](https://github.com/tehmugi/patches_release) (CRC32 `C7944E4E`).
2. Lancer `python -X utf8 outils/fabriquer.py`. Le résultat est `travail/evagos2_fr.iso`. Les « textes manquants » annoncés sont des pages vides.
3. Fabriquer le patch :
   ```
   xdelta3 -e -9 -S djw -B 420000000 -A= -s original/ULJM-05477.iso travail/evagos2_fr.iso evangelion-gos2-fr.xdelta
   ```

`--essai t1104` fabrique `travail/essai.iso`, qui démarre directement par ce script, avec des sauvegardes à part.

## Corriger une réplique
Modifier sa ligne dans `texte/<script>.tsv` : `identifiant<tab>français`. L'identifiant est la voix (`v17002`), ou l'étiquette du script et le numéro de la réplique (`ETIQUETTE.2`), ou `choix1`.
- `|` sépare les morceaux affichés l'un après l'autre avec la voix : en garder autant que l'original.
- `=` en tête : morceaux assemblés par le script, posés tels quels.
- `+` en tête : suite sur la même ligne que la page déjà affichée.

Puis relancer `outils/fabriquer.py`, qui contrôle la longueur et les caractères. Les noms de lieux sont dans `texte/lieux.txt`.

## Fonctionnement du jeu
- `SCRIPT.THFS` : 187 scripts en texte. Leur longueur est libre.
- **Accents** : le jeu lit le Shift-JIS étendu (`shift_jisx0213` en Python), et sa police contient déjà les lettres accentuées. Seule retouche : la largeur de l'apostrophe courbe.
- `@c` commence une page, `@n` va à la ligne. Un `print` sans `@` continue la ligne.
- Le jeu ne coupe pas les lignes trop longues : le texte sort de l'écran.
- `select` : texte coupé à 254 points, cadre de 7,6 points par octet.
- `select.ic` : menus de déplacement. Le nom du lieu doit être identique dans une table de l'EBOOT, sinon la vignette disparaît.
- EBOOT.BIN du patch anglais non chiffré. Adresse mémoire = position dans le fichier - 0x54 + 0x8804000.
- Boutons : croix = valider, rond = annuler. L'échange est fait à la lecture de la manette (appel en 0x884c0cc). Voir `boutons()` dans `programme.py`.
- Les `n10xxx` rejouent des scènes des `t...` pour le menu « Choix des scènes ».

## Images
`outils/images.py` redessine les menus, les titres de chapitres, les cartons, le bandeau télévisé et le générique. Les autres images viennent du patch anglais.

Exception : `outils/fabriquer.py` reprend telles quelles, dans le jeu japonais, les illustrations que le patch anglais 1.02 avait décensurées (`D_ORIGINE`).
