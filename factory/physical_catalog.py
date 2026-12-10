"""Lesson 4 catalog v2 (BRIEF-46): physical systems, product shapes, text geometry.

Every prose field is authored here and compiled verbatim. META-PROMPT v2.3 asks for concrete nouns and physical facts
(rules 4-6, STEP 4-6), so each system carries its scene, build, material, tool, pre-action pose, travel path, light,
payoff, sound and video physics. The six CONTRACT fields stay inside the bounded grammar of physical_hook.grade().
Prose rules for authors: no quotation marks or apostrophes, and none of the bare verbs that the copy gate reads as a
text directive (see lesson_models.visible_strings) - tests/test_brief46.py enforces both for every system and angle.

A system is one causal chain: one actuator, one contact, one direction, one response that the first frame already
promises. `beats` are the three moving phases; `rest` is the settled end state that the final hold shows.
"""
import re

CATALOG=2  # cards locked before BRIEF-46 carry no `catalog` key: grade() still reads them, the compilers ask to lock again

SYSTEMS={
 'soap_cut':dict(object='one bar of handmade soap moulded as {shape}',material='firm waxy cold-process soap',
  actuator='one wide stainless-steel knife blade',contact='the blank lower edge of the top face',vector='straight down through the blank lower margin',
  response='the blank lower end shears off as one clean slice',end='the cut slice rests below the intact headline',support='horizontal',position='above',
  scene='A pale oak cutting board on a honed dark-stone kitchen counter. Behind it the room falls away into a soft, dark, out-of-focus wall with no objects.',
  build='It is about 15 cm long and 2.5 cm thick with softly bevelled edges, and it lies flat on the board with its long axis running up the frame.',
  body='The soap is firm and waxy and dense all the way through, cast in two layers: a cream-white top layer over a vivid coral base layer of the same thickness, and the coral band shows plainly along every side wall. Its surface is satin and dry, opaque, with a soft sheen and faint mould lines. Under a blade it parts cleanly like cold butter and leaves a smooth matte cut face of cream over coral. A cut piece keeps its form, tips over under its own weight and lands with no bounce.',
  tool='The blade is brushed steel, about 5 cm tall, rigid and cold, with a mirror-bright bevel along its cutting edge.',
  pose='The blade hovers horizontally above the blank lower third of the bar, cutting edge down and level, about one centimetre above the soap and square to the long axis of the bar. A thin line of shadow on the surface directly below the edge shows the gap and marks where the cut will start. Its handle runs out of the right edge of the frame.',
  path='It will travel one way only: straight down through the soap until it stops against the board. Its single line of contact crosses the blank lower third, well below the last line of lettering. Clear board lies in front of the lower end of the bar, towards the bottom of the frame, where the cut slice will land.',
  light='Soft daylight from a window at upper left rakes across the bar, laying a gentle sheen on the soap and a bright glint on the blade edge. Palette: cream and coral soap, deep navy lettering, warm oak, dark stone.',
  action='the blade presses straight down through the blank lower end of the soap bar in one slow, even stroke and stops against the board',
  beats=['the blade settles onto the soap and its edge sinks the first millimetres, raising a fine curl of soap along the bevel',
         'the blade keeps descending at the same slow speed, parting the soap and exposing a clean two-tone cut face, cream over vivid coral',
         'the edge reaches the board; the cut slice separates, tips forward and lands flat with its two-tone cut face up'],
  rest='the blade rests against the board, the slice lies in front of the bar, and the two-tone cut face and the untouched headline are both clear',
  force='straight down toward the board, perpendicular to the top face and away from the lettering; slow constant speed; total travel: the gap plus the full thickness of the bar; no sawing, no sideways drift, no second stroke',
  physics='the soap is firm and waxy and parts like cold butter; the cut face is smooth and matte, cream over vivid coral, matching the band on the side walls; thin waxy curls gather on the blade; the slice keeps its form, tips under its own weight and lands with no bounce',
  secondary='the cut slice tips forward once',payoff='one clean cut opens a two-tone face of cream over vivid coral',deforming='the blank lower third of the bar',
  sound='close-mic ASMR: a dry, waxy, squeaking crunch as the steel parts the soap, one soft tap as the edge meets the wood, a muffled thud as the slice lands',
  watch='нож может начать пилить или уйти вбок; срез обязан остаться в пустой нижней трети, надпись не трогать',
  mark='STRONG',mark_reason='clean cut, a two-tone cut face already promised by the side walls, and a crisp sound; the classic satisfying mechanic'),
 'sand_slice':dict(object='one block of kinetic sand pressed as {shape}',material='dense damp kinetic sand',
  actuator='one flat steel bench scraper',contact='the blank lower edge of the top face',vector='straight down through the blank lower margin',
  response='the blank lower end is cut free as one slice that crumbles into soft layers',end='the crumbled slice rests below the intact headline',support='horizontal',position='above',
  scene='A matte black slate tray on a pale concrete worktop. The background is a plain, softly lit, out-of-focus grey wall with no objects.',
  build='It is about 15 cm long and 3 cm thick with crisp moulded edges, and it lies flat on the tray with its long axis running up the frame.',
  body='The sand is fine-grained, cool and slightly damp, packed firm enough to hold razor-sharp edges, the same teal colour all the way through. Its surface is velvety and matte with visible grains and no shine. Under a blade it cuts with a clean face that then slumps slowly. A cut piece holds for a moment, then crumbles into soft layered flakes that settle where they fall.',
  tool='The scraper is a flat rectangle of brushed steel, about 10 cm wide, rigid, with a straight thin lower edge.',
  pose='The scraper stands vertically above the blank lower third of the block, thin edge down and level, about one centimetre above the sand and square to the long axis of the block. A thin line of shadow on the surface directly below the edge shows the gap and marks where the cut will start. Its handle runs out of the top right edge of the frame.',
  path='It will travel one way only: straight down through the sand until it stops against the tray. Its single line of contact crosses the blank lower third, well below the last line of lettering. Clear tray lies in front of the lower end of the block, towards the bottom of the frame, where the cut sand will settle.',
  light='Low warm light from the left rakes across the grainy top face; the lettering reads solid black against the teal. Palette: teal sand, black sand lettering, black slate, pale concrete, one steel highlight.',
  action='the scraper presses straight down through the blank lower end of the sand block in one slow, even stroke and stops against the tray',
  beats=['the scraper settles onto the sand and its edge sinks the first millimetres, pushing up a tiny ridge of grains',
         'the scraper keeps descending at the same slow speed, leaving a clean vertical cut face',
         'the edge reaches the tray; the cut end leans away and crumbles into soft layered flakes that settle on the tray'],
  rest='the scraper rests against the tray, the flakes lie settled in front of the block, and the untouched headline is clear',
  force='straight down toward the tray, perpendicular to the top face and away from the lettering; slow constant speed; total travel: the gap plus the full thickness of the block; no sawing, no sideways drift, no second stroke',
  physics='the sand cuts cleanly, holds its vertical face for a moment, then the freed end slumps and breaks into soft layered flakes; grains never fly upward; the flakes settle and stop',
  secondary='the cut end crumbles once',payoff='a block that looked solid gives way in one clean, crumbling slice',deforming='the blank lower third of the block',
  sound='close-mic ASMR: a crisp granular crunch as the steel passes through the sand, a soft hiss of settling grains, one dull tap on the slate',
  watch='песок может осыпаться по всей длине; крошиться должен только отрезанный нижний конец, буквы остаются чёткими',
  mark='STRONG',mark_reason='the best-known satisfying cut; grains and sound carry the hook'),
 'clay_slice':dict(object='one damp clay slab cut as {shape}',material='damp clay',actuator='one straight blade',contact='one empty lower edge',vector='downward through the blank margin',
  response='the blank margin is cut free as one soft slice',end='the soft slice rests below the intact headline',support='horizontal',position='above',
  scene='A grey canvas-covered pottery bench. The background is a softly lit, out-of-focus studio wall with no objects.',
  build='It is about 16 cm long and 2 cm thick with wire-cut sides, and it lies flat on the canvas with its long axis running up the frame.',
  body='The clay is soft, cool and dense with a smooth leather-hard skin, deep terracotta all the way through. Its surface is matte and slightly damp with fine drag marks. Under a blade it parts slowly and smears a little, leaving a smooth, slightly glossy cut face. A cut piece stays in one soft slab, sags a little and lies where it lands.',
  tool='The blade is a straight steel potter knife with a thin clean edge and a plain wooden handle.',
  pose='The blade is held level above the blank lower third of the slab, edge down, about one centimetre above the clay and square to the long axis of the slab. A thin line of shadow on the surface directly below the edge shows the gap and marks where the cut will start. Its wooden handle runs out of the right edge of the frame.',
  path='It will travel one way only: straight down through the blank lower margin until it stops against the bench. Its single line of contact crosses the blank lower third, well below the last line of lettering. Clear canvas lies in front of the lower end of the slab, towards the bottom of the frame, where the cut slice will rest.',
  light='Cool north light from the upper right skims the slab; the slip-filled lettering reads white against the clay. Palette: terracotta clay, white lettering, grey canvas, one steel highlight.',
  action='the blade presses straight down through the blank lower margin of the clay slab in one slow stroke and stops against the bench',
  beats=['the blade settles onto the clay and its edge sinks the first millimetres, lifting a thin lip of clay on each side',
         'the blade keeps descending at the same slow speed, parting the clay and leaving a smooth, slightly glossy cut face',
         'the edge reaches the bench; the cut slice comes free, leans away from the slab and sags flat onto the canvas'],
  rest='the blade rests against the bench, the soft slice lies in front of the slab, and the untouched headline is clear',
  force='straight down toward the bench, perpendicular to the top face and away from the lettering; slow constant speed; total travel: the gap plus the full thickness of the slab; no sawing, no sideways drift, no second stroke',
  physics='the clay is soft and dense and parts slowly with a faint smear; the cut face is smooth and slightly glossy; the slice stays in one soft piece and sags as it lands; nothing crumbles or snaps',
  secondary='the cut slice sags once',payoff='soft clay parts in one slow cut and leaves a glossy cut face',deforming='the blank lower margin of the slab',
  sound='close-mic ASMR: a soft, wet, sticky slicing sound, a faint squeak of steel on clay, one muted tap on the bench',
  watch='глина может тянуться за ножом и смазать край надписи; резать только пустое нижнее поле',
  mark='STRONG',mark_reason='a slow wet cut is tactile and stays far from the lettering'),
 'foam_compress':dict(object='one memory-foam block cut as {shape}',material='open-cell foam',actuator='one broad platen',contact='one lower surface patch',vector='inward from the right',
  response='the lower foam cells compress',end='compression stops before the protected headline',support='horizontal',position='right',
  scene='A white laminate lab bench with one low fixed stop of the same white laminate. The background is a plain, evenly lit, out-of-focus pale wall with no objects.',
  build='It is about 16 cm tall and 6 cm thick with clean cut faces, and it stands upright on the bench, its broad front face towards the camera and its whole left side braced against the fixed stop.',
  body='The foam is soft, slow-recovering memory foam with fine open cells, pale lavender all the way through. Its surface is matte and slightly porous. Under pressure it squashes smoothly and bulges at the sides, with no tearing. Nothing detaches from it.',
  tool='The platen is a flat block of brushed aluminium, about 6 cm tall, rigid, with a smooth vertical pressing face.',
  pose='The platen stands on the bench at the right of the block, its flat face parallel to the right side of the block and about one centimetre away from the blank lower right patch, with a thin line of shadow between them that shows the gap. Its arm runs out of the right edge of the frame.',
  path='It will travel one way only: horizontally inward from the right into the blank lower right patch, towards the fixed stop that holds the block in place. Its single patch of contact is on the lower right side, below and to the right of the lettering. The bench in front of the block is clear.',
  light='Soft even light from the upper left with a gentle shadow to the right. Palette: pale lavender foam, white bench, brushed aluminium.',
  action='the platen pushes horizontally inward from the right into the blank lower right patch of the foam block in one slow stroke and stops',
  beats=['the platen closes the last millimetres and its face touches the foam, which dimples at once',
         'the platen keeps pushing inward at the same slow speed and the lower right of the block squashes into soft folds against the stop',
         'the platen reaches the end of its stroke and the squeezed foam bulges gently above and below the contact patch'],
  rest='the platen holds the foam squeezed, the block has not slid, and the compression has stopped short of the untouched headline',
  force='horizontally inward from the right, perpendicular to the right side of the block and below the lettering; slow constant speed; total travel: the gap plus one third of the block width; no vertical drift, no second stroke',
  physics='the foam squashes smoothly into soft folds and bulges at the sides; the fixed stop keeps the block from sliding; the foam never tears, cracks or sheds pieces; the upper part of the block stays upright and still',
  secondary='the foam bulges once around the contact patch',payoff='the lower corner squashes into soft slow folds while the headline stays untouched',deforming='the blank lower right patch of the block',
  sound='close-mic ASMR: a soft, airy, squeaking squash of foam cells, a faint hiss of escaping air',
  watch='блок может поехать или смяться целиком; сжимается только нижний правый угол, упор слева неподвижен',
  mark='RISKY',mark_reason='needs the fixed stop: a free-standing block slides away instead of squashing'),
 'paper_press':dict(object='one thick cotton-paper card die-cut as {shape}',material='matte paper fibers',actuator='one broad wooden stamp',contact='one lower blank corner',vector='downward towards the table',
  response='the blank corner folds under pressure',end='one visible crease remains; the protected headline stays flat',support='horizontal',position='above',
  scene='A dark walnut desk. The background is a softly lit, out-of-focus study wall with no objects.',
  build='It is about 16 cm long and 2 mm thick with a soft deckled edge, and it lies flat on the desk with its long axis running up the frame; its lower right corner curls about one centimetre up off the desk, bending along one straight line across that corner.',
  body='The card is stiff cotton paper with a soft toothy surface, warm white all the way through. It is matte and dry with visible fibres at the edge. Under pressure it bends along the line of the curl, then takes a sharp permanent crease there. Nothing detaches from it.',
  tool='The stamp is a broad block of pale beech wood with a flat smooth base, about 5 cm wide, and a turned handle.',
  pose='The stamp hangs vertically, base down and level, about one centimetre above the lifted blank lower right corner of the card. A small shadow on the surface directly below the base shows the gap and marks the point of contact. Its handle runs out of the top right edge of the frame.',
  path='It will travel one way only: straight down onto the lifted corner until the corner lies flat against the desk. Its single contact is that blank lower right corner, well below the last line of lettering. The rest of the card stays clear of the stamp.',
  light='Warm lamp light from the upper left skims the card, deepening the shadow under the lifted corner. Palette: warm white card, black lettering, dark walnut, pale beech.',
  action='the stamp presses straight down onto the lifted blank corner of the card in one slow stroke until the corner lies flat against the desk',
  beats=['the stamp settles onto the lifted corner, which begins to bend along the line of its curl',
         'the stamp keeps descending at the same slow speed and the corner folds down towards the desk',
         'the stamp presses the corner flat against the desk and one sharp crease forms along the line of the curl'],
  rest='the stamp rests on the flattened corner, the crease is sharp, and the headline lies flat and untouched',
  force='straight down toward the desk, perpendicular to the card and away from the lettering; slow constant speed; total travel: the gap plus the height of the curl; no sliding, no second stroke',
  physics='the paper bends along the line of the curl, then takes one sharp permanent crease there; fibres never tear; the rest of the card stays flat and still',
  secondary='the card edge next to the corner lifts a millimetre once',payoff='one sharp crease is pressed into the blank corner',deforming='the blank lower right corner of the card',
  sound='close-mic ASMR: a dry papery crackle as the corner folds, one soft wooden knock on the desk',
  watch='карточка может поехать под штампом; складка одна, по линии загиба угла',
  mark='WEAK',mark_reason='a quiet mechanic with a small payoff; use it only when a calm look is wanted'),
 'wax_press':dict(object='one solid wax tablet cast as {shape}',material='opaque wax',actuator='one blunt metal probe',contact='the lower unlettered edge',vector='downward into the wax',
  response='wax yields and piles around the contact',end='a shallow indentation holds',support='horizontal',position='above',
  scene='A brushed brass tray on a dark green leather desk pad. The background is a softly lit, out-of-focus wall with no objects.',
  build='It is about 15 cm long and 2 cm thick with rounded cast edges, and it lies flat on the tray with its long axis running up the frame.',
  body='The wax is dense and slightly soft, like a cool candle, deep burgundy all the way through. Its surface is satin with a faint bloom and small casting ripples. Under a blunt point it yields slowly and piles into a smooth raised rim. Nothing detaches from it.',
  tool='The probe is a short rod of polished steel with a rounded tip the size of a fingertip.',
  pose='The probe hangs vertically, tip down, about one centimetre above the centre of the blank lower third of the tablet. A small shadow on the surface directly below the tip shows the gap and marks the point of contact. Its shaft runs straight up and out of the top edge of the frame.',
  path='It will travel one way only: straight down into the wax to a depth of about half the tablet. Its single point of contact is in the blank lower third, well below the last line of lettering. The space above the probe is clear.',
  light='Warm light from the upper left gives the wax a soft satin glow and the steel one clean highlight. Palette: burgundy wax, cream lettering, brass, dark green.',
  action='the probe presses straight down into the blank lower third of the wax tablet in one slow stroke and stops',
  beats=['the probe tip settles onto the wax, which dimples at once',
         'the probe keeps descending at the same slow speed and the wax yields, piling into a smooth raised rim around the tip',
         'the probe reaches half depth and the rim of displaced wax stands full and glossy'],
  rest='the probe stays in the wax, the indentation with its glossy rim is clear, and the headline is untouched',
  force='straight down into the wax, perpendicular to the top face and away from the lettering; slow constant speed; total travel: the gap plus half the thickness of the tablet; no twisting, no sideways drift, no second stroke',
  physics='the wax yields slowly like cool candle wax and piles into a smooth raised rim; it never cracks, chips or melts; the rest of the tablet stays still',
  secondary='a rim of wax rises once',payoff='a smooth deep dimple with a glossy rim',deforming='the blank lower third of the tablet',
  sound='close-mic ASMR: a soft, dense, squeaking press into wax, one faint creak',
  watch='воск может треснуть или поплыть; только одна вмятина с валиком в пустой нижней трети',
  mark='WEAK',mark_reason='a small indentation is a modest payoff next to a cut'),
 'ice_press':dict(object='one slab of frosted ice cast as {shape}',material='frosted ice',actuator='one blunt wedge',contact='a single bottom corner',vector='downward against a supporting table',
  response='one localized crack branches from contact',end='two connected portions rest without covering the headline',support='horizontal',position='above',
  scene='A chilled steel tray on a dark slate counter. The background is a softly lit, out-of-focus cold-blue wall with no objects.',
  build='It is about 16 cm long and 4 cm thick with softly melted edges, and it lies flat on the tray with its long axis running up the frame. One shallow straight groove is scored across the blank lower right corner, from the lower edge to the right edge.',
  body='The ice is hard and brittle, uniformly frosted and opaque white through its whole thickness, with no visible cracks or bubbles. Its surface is dry frost with a faint sparkle. Under a point load it never bends: it fractures along the scored groove. The broken corner stays exactly where it is on the rigid tray.',
  tool='The wedge is a short blunt chisel of dark forged steel with a flat striking face.',
  pose='The wedge stands vertically, tip down, about one centimetre above the blank lower right corner of the slab, outside the scored groove. A small shadow on the surface directly below the tip shows the gap and marks the point of contact. Its body runs straight up and out of the top right edge of the frame.',
  path='It will travel one way only: straight down onto that corner against the tray. Its single point of contact is the blank lower right corner, well below the last line of lettering. The tray around that corner is clear.',
  light='Cold daylight from the upper left gives the frost a soft sparkle and a fine shadow in the scored groove; the steel stays dark. Palette: white frost, deep blue lettering, cold steel, dark slate.',
  action='the wedge presses straight down onto the blank lower right corner of the ice slab in one short firm stroke and stops',
  beats=['the wedge tip settles onto the corner and the frost under it whitens',
         'the wedge bears down and one fine crack runs along the scored groove from edge to edge',
         'the crack opens to a hairline along the whole groove and a little frost dust jumps from it'],
  rest='the wedge rests on the corner, the hairline crack follows the groove, both portions lie where they were, and the headline is untouched',
  force='straight down against the tray, perpendicular to the top face and away from the lettering; one short firm push at a steady speed; total travel: the gap plus two millimetres of bite; no hammering, no sideways drift',
  physics='the ice is brittle and fractures only along the scored groove; no shards fly; the two portions stay touching; the lettered part never cracks',
  secondary='a little frost dust jumps from the crack once',payoff='one crack snaps along the scored groove',deforming='the blank lower right corner of the slab',
  sound='close-mic ASMR: a tight creak of loaded ice, one sharp dry crack, a faint tick of settling',
  watch='трещина может уйти в надпись, как 09.10.2026; ломается только угол по насечке',
  mark='RISKY',mark_reason='a crack can leave the scored groove: on 09.10.2026 an unscored block fractured through the lettering (LESSON-10b32a2b5d15)'),
 'elastic_pull':dict(object='one continuous rubber strap with a wide flat label area',material='opaque elastic rubber',actuator='one rounded hook',contact='the exposed lower loop',vector='downward away from the stable label',
  response='the lower loop stretches continuously',end='tension settles with the label stable',support='vertical',position='inside',
  scene='A matte charcoal pegboard wall. The background is the same evenly lit board, softly out of focus at the edges, with no objects.',
  build='The strap hangs from one steel peg at the top of the frame: a wide flat label area about 12 cm tall, narrowing below it into one closed loop about 6 cm long.',
  body='The rubber is thick, matte and springy, mustard yellow all the way through, with a fine moulded grain. Under a pull it stretches smoothly and thins with no tearing, then eases back. Nothing detaches from it.',
  tool='The hook is one rounded steel hook with a smooth inner curve, its stem pointing straight down.',
  pose='The hook hangs inside the lower loop, its curve about one centimetre above the bottom of the loop and touching nothing. Its stem runs straight down through the loop and out of the bottom edge of the frame.',
  path='It will travel one way only: straight down, away from the label area, meeting the bottom of the loop and carrying it down. Its single point of contact is the bottom of the lower loop, well below the last line of lettering. Clear board lies below the loop.',
  light='Soft even light from the upper left with a short shadow below the strap. Palette: mustard rubber, black lettering, charcoal board, steel.',
  action='the hook pulls the lower loop of the rubber strap straight down in one slow stroke and stops',
  beats=['the hook drops the last millimetres onto the bottom of the loop, which tightens around its curve',
         'the hook keeps pulling down at the same slow speed and the loop stretches long and thin',
         'the hook reaches the end of its stroke and the stretched loop quivers once'],
  rest='the hook holds the loop taut and still, and the label area has not moved',
  force='straight down away from the label area, parallel to the board; slow constant speed; total travel: the gap plus about the length of the loop; no swinging, no second pull',
  physics='the rubber stretches smoothly and thins with no tearing; the label area stays the same size and flat; the loop quivers once when the pull stops',
  secondary='the loop quivers once',payoff='the loop stretches long and taut and holds',deforming='the lower loop of the strap',
  sound='close-mic ASMR: a low rubbery creak rising in pitch as the loop stretches, one soft twang when it settles',
  watch='растяжение может потянуть за собой поле с надписью; тянется только нижняя петля',
  mark='RISKY',mark_reason='a long stretch can drag the label area with it; the strap is not a moulded product shape'),
}
RICH=('support','position','scene','build','body','tool','pose','path','light','action','beats','rest','force','physics','secondary','payoff','deforming','sound','watch','mark','mark_reason')

# SHAPE-SAFE (rule 4): the silhouette carries the meaning of the angle; never a plain brick. Third field: where the
# lettering may not go, because the silhouette has a feature there.
SHAPES={
 'spam_calls':('a smartphone','a tall slab with evenly rounded corners, a shallow raised rim around its top face and one small oval speaker slot near the top edge; it has no screen, no icons and no buttons','below the speaker slot and inside the raised rim'),
 'data_brokers':('a file folder','a tall slab with square lower corners and one raised index tab projecting from the right half of its top edge','below the index tab'),
 'identity_theft':('an ID badge','a tall slab with rounded corners and one slim lanyard slot cut through near the top edge','below the lanyard slot'),
 'scammers':('a prize ticket','a tall slab with one half-round notch in the middle of each short end','between the two notches, clear of both'),
 'fake_sites':('a padlock','a broad body with rounded corners and one thick arched shackle rising from its top edge','on the body only, never on the shackle'),
 'leaks':('a shield','a broad slab with a flat top edge, straight sides and a lower end that tapers to one blunt point','on the broad upper part, above the taper'),
}
# A corner mechanism needs a lower right corner; the shield tapers to a point instead.
CORNER_SYSTEMS=('paper_press','ice_press')

# Trigger families are editorial mappings to actual mechanisms, not arbitrary
# first-N catalog entries. Each hook can narrow the preferred metaphor further.
TRIGGERS={
 'spam_calls':('repeated interruption and pressure','pressure',('soap_cut','sand_slice','clay_slice','foam_compress','paper_press','elastic_pull','ice_press')),
 'data_brokers':('personal information listed and sold','removal',('clay_slice','soap_cut','sand_slice','paper_press','wax_press','foam_compress','elastic_pull')),
 'identity_theft':('identity exposed and fragile','exposure',('soap_cut','sand_slice','ice_press','wax_press','paper_press','clay_slice','elastic_pull')),
 'scammers':('manipulation and escalating tension','tension',('elastic_pull','sand_slice','foam_compress','soap_cut','paper_press','clay_slice','ice_press')),
 'fake_sites':('deceptive surface hiding the source','surface',('clay_slice','soap_cut','sand_slice','wax_press','paper_press','foam_compress','ice_press')),
 'leaks':('a breach spreading from one weak point','exposure',('soap_cut','sand_slice','clay_slice','wax_press','foam_compress','elastic_pull')),
}
MEANING={'paper_press':'repeated pressure leaves a visible mark', 'foam_compress':'interruptions compress available space',
         'elastic_pull':'a persistent source keeps tension on the same object', 'wax_press':'exposure leaves a trace',
         'clay_slice':'a visible removal separates a layer from its source', 'ice_press':'one breach propagates from visible contact',
         'soap_cut':'one clean cut exposes what was hidden inside', 'sand_slice':'what looked solid gives way at one touch'}

TEXT_GEOMETRY={
 'paper_press':('letterpress black ink on the flat upper paper face','upper two thirds of the card face, above the lifted blank lower corner'),
 'elastic_pull':('screen-printed black lettering on the wide flat rubber label','wide upper label area, above the lower stretching loop'),
 'wax_press':('engraved lettering filled with cream wax on the upper wax face','upper two thirds of the top face, above the blank lower third'),
 'foam_compress':('screen-printed deep-violet ink on the upper front foam face','upper two thirds of the front face, above and left of the lower right compression patch'),
 'clay_slice':('engraved lettering filled with white slip on the upper clay face','upper two thirds of the top face, above the blank lower slicing margin'),
 'ice_press':('engraved lettering filled with deep-blue pigment on the upper frosted face','upper two thirds of the top face, above the blank lower fracture corner'),
 'soap_cut':('inlaid deep-navy soap lettering set flush into the cream top face','upper two thirds of the top face, above the blank lower third'),
 'sand_slice':('inlaid black sand lettering set flush into the teal top face','upper two thirds of the top face, above the blank lower third'),
}
PHYSICAL_CUES={
 'pressure':r'call|phone|ring|interrupt|block|stop|again|number',
 'removal':r'list|sell|sold|broker|remov|search|address|data',
 'exposure':r'expos|leak|breach|stolen|theft|identity|password|data',
 'tension':r'scam|trick|fraud|pressure|click|link|steal',
 'surface':r'fake|site|click|link|look|real|scam',
}
# One mechanism cue per system: (actuator kind, response vocabulary). grade() checks these, not literal wording.
CUES={'paper_press':('stamp','fold|crease'), 'elastic_pull':('hook','stretch|tension'),
      'wax_press':('probe','yield|indent'), 'foam_compress':('platen','compress'),
      'clay_slice':('blade','shaving|slice'), 'ice_press':('wedge','crack|fracture'),
      'soap_cut':('blade','slice|cut|shear'), 'sand_slice':('scraper','slice|cut|crumbl')}
# What each enumerated actuator kind looks like, told to the frame critic: on 10.10.2026 a live critic called the bench
# scraper a blade, and a kind that two tools can claim proves nothing.
KINDS={'blade':'a knife blade: long and narrow, with a point or a handle in line with its cutting edge',
       'scraper':'a flat rectangular plate held upright, wider than tall, with one straight lower edge and a handle at a top corner',
       'stamp':'a block with a flat base and a handle on top','probe':'a rod with a rounded tip','platen':'a flat rigid pressing plate that moves sideways',
       'wedge':'a short chisel with a blunt tip','hook':'a curved hook on a stem'}
# COMPOSITION AND CAMERA: one locked view per layout family.
VIEWS={
 'flat':'Locked high three-quarter view from the near side, with a 50 mm lens look. The entire object sits inside the frame with margin on every side; the headline is the first thing read, in the upper middle of the frame; the actuator and the blank contact zone sit in the lower middle. The whole lettered face is in sharp focus.',
 'foam_compress':'Locked eye-level view, turned slightly towards the right side of the block, with a 50 mm lens look. The entire block sits inside the frame with margin on every side; the headline is the first thing read, in the upper middle of the frame; the platen and the blank contact patch sit at the lower right. The whole lettered face is in sharp focus.',
 'elastic_pull':'Locked straight-on view with a 50 mm lens look. The entire strap sits inside the frame with margin on every side; the headline is the first thing read, in the upper middle of the frame; the hook and the loop sit in the lower third. The whole label area is in sharp focus.',
}
# TARGET VIDEO MODEL (STEP 1/5): exact name, version and mode. `schema` says whether the Higgsfield schema of the model was
# captured (HIGGSFIELD-FACTS-2026-10-08.json: SD_seedance_2_0 - start_image, duration 4-15, generate_audio: bool). Only a
# captured schema lets the factory bind the keyframe as the first frame, ask for sound and call the handoff ready to send.
# For the other models nothing is assumed: min/max_duration is the range this compiler will write a timeline for (the
# lesson minimum of three seconds), the keyframe stays an image reference, and the handoff says the schema is not captured.
VIDEO_MODELS={'seedance_2_0':dict(name='Seedance 2.0 I2V',schema='captured',start_frame='start_image',min_duration=4,max_duration=15,params={'generate_audio':True}),
              'kling3_0':dict(name='Kling 3.0 I2V',schema='not captured',start_frame='image_references',min_duration=3,max_duration=15,params={}),
              'gemini_omni_flash_1_1':dict(name='Gemini Omni Flash 1.1 I2V',schema='not captured',start_frame='image_references',min_duration=3,max_duration=15,params={}),
              'veo3_1':dict(name='Veo 3.1 I2V',schema='not captured',start_frame='image_references',min_duration=3,max_duration=15,params={})}
SETTINGS='9:16; highest available quality; high-resolution output.'
NUMBER=('zero','one','two','three','four','five')

# Catalog 1 (before BRIEF-46): what grade() compares a card without `catalog` against, so stored cards and their PROVEN
# evidence keep the status they had. The compilers do not build prompts from them.
LEGACY_OBJECTS={'paper_press':'one thick paper card','elastic_pull':'one continuous rubber strap with a wide flat label area','wax_press':'one solid wax tablet',
                'foam_compress':'one rectangular foam block','clay_slice':'one clay slab','ice_press':'one opaque ice block'}
LEGACY_TRIGGERS={'spam_calls':('paper_press','foam_compress','elastic_pull','wax_press','ice_press'),
                 'data_brokers':('clay_slice','paper_press','wax_press','elastic_pull','foam_compress'),
                 'identity_theft':('ice_press','wax_press','paper_press','clay_slice','elastic_pull'),
                 'scammers':('elastic_pull','foam_compress','paper_press','clay_slice','ice_press'),
                 'fake_sites':('clay_slice','wax_press','paper_press','foam_compress','ice_press'),
                 'leaks':('ice_press','clay_slice','wax_press','elastic_pull','paper_press')}


def hero(system,angle):
    """SHAPE-SAFE object name for this system and angle."""
    return SYSTEMS[system]['object'].format(shape=SHAPES[angle][0])


def hook_lines(text):
    """Deterministic line breaks (TEXT-SAFE: case and breaks are stated, not left to the image model).

    Each sentence starts a new line and wraps greedily at 16 characters - the width image models keep on a narrow
    product face (the live frames of 10.10.2026 wrapped a 19-character line this way). Five lines at most: the
    width grows by two characters until the copy fits.
    """
    sentences=[[]]
    for word in text.split():
        sentences[-1].append(word)
        if word[-1] in '?!.':sentences.append([])
    sentences=[x for x in sentences if x];width=16
    while True:
        rows=[]
        for sentence in sentences:
            line=''
            for word in sentence:
                if line and len(line)+1+len(word)>width:rows.append(line);line=word
                else:line=(line+' '+word).strip()
            rows.append(line)
        if len(rows)<=5:return rows
        width+=2


def line_plan(text):
    """Line breaks in words, with no second quotation of the copy (the copy gate reads every quotation as visible text)."""
    rows=hook_lines(text)
    if len(rows)==1:return 'one centered line'
    bare=lambda word:re.sub(r'^\W+|\W+$','',word)  # the word is named without its punctuation or quotation marks
    ends=['line '+str(i+1)+' ends after the word '+bare(r.split()[-1]) for i,r in enumerate(rows[:-1])]
    return 'exactly '+NUMBER[len(rows)]+' centered lines and no more: '+', '.join(ends)
