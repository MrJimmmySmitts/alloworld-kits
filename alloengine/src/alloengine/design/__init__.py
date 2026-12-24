"""A game's design document, in one set pattern, half of it read from the game itself.

``python -m alloengine.design mygame`` writes ``docs/design.md``. Its sections are always the
same, in the same order (:data:`~alloengine.design.pattern.SECTIONS`). What the code can say (the
controls, every element by its role, the kits used) is filled in from the game, between marks;
the rest is for its maker to write, and is never touched. Run it again after a change, or with
``--check`` among the game's checks, and the document can't drift from the game.

* :mod:`~alloengine.design.survey` - what the game is made of, read from its package.
* :mod:`~alloengine.design.facts` - that, in words.
* :mod:`~alloengine.design.pattern` - the sections, and putting the two halves together.
* :mod:`~alloengine.design.page` - the whole as a web page in the game's colours (the
  ``design`` extra).
"""
