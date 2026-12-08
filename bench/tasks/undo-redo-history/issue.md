# Undo and redo corrupt the document

Two problems with undo/redo in the editor:

1. After undoing something and then typing, pressing Redo brings back the
   undone edit in the wrong place and mangles the text. Once you make a new
   edit, there should be nothing left to redo.
2. Undoing a "Replace all" changes too much. In "cat dog", replacing "cat"
   with "dog" and then undoing gives "cat cat" instead of "cat dog".
