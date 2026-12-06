# Labelling guidelines

`gold_group` is a short slug. Two rows get the same slug if and only if they are the **same item**.

**Same item** = a buyer could accept either one against a single purchase spec, without reopening the quote.
So the same item type plus the same price-moving attributes: colour, tip/size/width, capacity, strength/concentration, connectivity, variant (e.g. standard vs ergonomic), and original vs compatible for toner/ink.

Rules:
1. Brand and manufacturer model are ignored, except for toner/ink cartridges: brand + model/reference + colour + original/compatible all matter.
2. Pack size is normalised away (a "50 UN" box and a single unit of the same pen are the same item). Different content measure (180 ml vs 200 ml cup, 8 GB vs 32 GB) is a different item.
3. Wording, order of fields, case, abbreviations and boilerplate ("De acordo com o TR") never matter.
4. Attribute absent from one description and present in another: same group if a buyer of the less specific one would plausibly accept the other; otherwise separate. Doubtful rows are marked in REVIEW.md.
5. Rows the pipeline wrongly kept (keyword match on a different product, e.g. a pencil sharpener, a book, a cable "for monitor") get their own true-item slug, never the group of the keyword they matched.
6. If the free-text tail contradicts the structured header, label by the more specific one and mark the row as doubtful.
7. Slug format: lowercase ascii, hyphens, main attributes only (`item-attr1-attr2`).

## in_scope

`in_scope` is `sim` if the row is really a common good of its category (the item type the pipeline looked for), `nao` if it is a pipeline false positive: a different product that only matched a keyword (e.g. a pencil sharpener or highlighter under `caneta`/`lapis`, a book under `papel sulfite`, bread or cake via `acucar`, a cable or camera via `monitor`) or a specialised/laboratory/industrial variant (reagent alcohol, industrial or enzymatic detergent). `gold_group` is still filled for every row.

## Per category (examples)

**escritorio**
- Pens: type + ink colour + tip. `caneta-esferografica-azul-media` (blue, medium tip, any brand/box size) is not `caneta-esferografica-azul-fina` or `caneta-esferografica-preta-fina`. Highlighters by colour (`marca-texto-verde`); CD/DVD marker, whiteboard marker, pen holder are other items.
- Tape: material kind + width x length. `fita-transparente-48x50` is not `fita-transparente-45x45` nor `fita-crepe-48x50` (masking).
- Stapler: type + sheet capacity tier. Desk staplers up to 25 sheets for 26/6 staples are one group; 30 sheets, 100 sheets, pliers type and professional (15 mm) are separate.
- Pencil/sharpener/paper: black graphite pencil by hardness; sharpener with vs without receptacle; A4 paper by weight (75 g vs 90 g) and kind (couche is not plain sulfite).
- Toner: one group per brand + reference + colour + original/compatible, e.g. `toner-hp-cf210a-compativel-preto` is not `toner-hp-cf210a-original-preto`.

**limpeza**
- Bleach (agua sanitaria): all active-chlorine 2-2.5 % bleach is one group.
- Alcohol: type + concentration + form. `alcool-etilico-70-liquido` is not `alcool-gel-70` nor `alcool-etilico-92-8-inpm`; laboratory reagent grades are their own groups.
- Disinfectant: active principle + concentration/form (`desinfetante-quat-15` is not `desinfetante-quat-0-4-pronto` nor `desinfetante-peroxido-2`).
- Detergent: household neutral liquid vs enzymatic vs industrial alkaline vs acid.
- Toilet paper: roll length + ply (`papel-higienico-30m-dupla` is not `papel-higienico-30m-simples` nor the 300 m rolao).

**perifericos_ti**
- Mouse: connectivity + kind (optical LED/laser merge; ball mouse separate; vertical separate); keyboard+mouse kit is its own item; mouse pad is another item.
- Keyboard: type (standard / extended / multimedia / Braille) + wired vs wireless.
- Pen drive: capacity only (`pen-drive-32gb`); USB version ignored.
- Monitor: size band + resolution (+ touch/ultrawide); `monitor-ate22pol-hd` is not `monitor-ate22pol-fullhd`. Anything else matching "monitor" (heart-rate monitor, cable, battery) is its own item.
- Headset: connection/use (RJ9 telephony, USB, P3 stereo, wireless); webcam by resolution.

**copa**
- Sugar: refined vs crystal vs brown vs organic. Bread, cake, biscuit matching "acucar" in ingredients are their own items.
- Coffee: form (roasted-ground / bean / soluble / green) + grade (traditional / superior / gourmet); intensity and vacuum packing ignored; grade "unico" (unspecified) is grouped with traditional.
- Mineral water: still/sparkling + returnable 20 L jug vs disposable; empty jugs and jug handles are other items; potable water is not mineral water.
- Disposable cup: capacity in ml.
