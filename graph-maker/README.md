# Graph Maker

Standalone, click-driven UI for building small graphs and exporting edges as `(u, v)` pairs.

## Usage

1. Open `graph-maker/index.html` in a browser (double-click the file or use `open graph-maker/index.html`).
2. Click empty space in the canvas to add nodes. Nodes are numbered in the order they are created.
3. Click one node and then another to add an undirected edge. Duplicate edges are ignored.
4. Drag nodes to reposition them. Use **Undo last edge** or **Reset canvas** to fix mistakes.
5. Copy or download the edge list from the right-hand panel; each line uses `(id1, id2)` format.

No build step or external dependencies are required.
