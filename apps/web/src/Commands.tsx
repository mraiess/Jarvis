import { useEffect, useRef, useState } from "react";
import { CornerDownLeft, Search, type LucideIcon } from "lucide-react";

export interface Command {
  label: string;
  icon: LucideIcon;
  keys?: string;
  run: () => void;
}

export function Commands({
  items,
  close,
}: {
  items: Command[];
  close: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [filter, search] = useState("");
  const [index, select] = useState(0);
  const results = items.filter((c) =>
    c.label.toLowerCase().includes(filter.trim().toLowerCase()),
  );
  useEffect(() => {
    const node = dialog.current!;
    node.showModal();
    return () => node.close();
  }, []);
  useEffect(() => {
    document
      .getElementById("cmd-" + index)
      ?.scrollIntoView({ block: "nearest" });
  }, [index]);
  function choose(command: Command) {
    dialog.current?.close();
    close();
    command.run();
  }
  return (
    <dialog
      className="palette"
      ref={dialog}
      aria-label="Command palette"
      onCancel={close}
      onClick={(event) => {
        if (event.target === event.currentTarget) close();
      }}
    >
      <section>
        <label>
          <Search />
          <input
            autoFocus
            role="combobox"
            aria-expanded="true"
            aria-controls="commands"
            aria-activedescendant={results[index] ? "cmd-" + index : undefined}
            aria-label="Find a command"
            placeholder="Find a command…"
            value={filter}
            onChange={(e) => {
              search(e.target.value);
              select(0);
            }}
            onKeyDown={(e) => {
              if (!results.length || e.nativeEvent.isComposing) return;
              if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                select(
                  (index + (e.key === "ArrowDown" ? 1 : -1) + results.length) %
                    results.length,
                );
              } else if (e.key === "Enter" && results[index]) {
                e.preventDefault();
                choose(results[index]);
              }
            }}
          />
          <kbd>Esc</kbd>
        </label>
        <div id="commands" role="listbox" aria-label="Commands">
          {results.map((item, i) => (
            <button
              key={item.label}
              id={"cmd-" + i}
              role="option"
              aria-selected={index === i}
              tabIndex={-1}
              onClick={() => choose(item)}
              onPointerMove={() => select(i)}
            >
              <item.icon />
              {item.label}
              {item.keys && <kbd>{item.keys}</kbd>}
            </button>
          ))}
        </div>
        {!results.length && <p role="status">No matching commands.</p>}
        <footer>
          <span>↑ ↓ &nbsp; Navigate</span>
          <span>
            <CornerDownLeft /> Select
          </span>
        </footer>
      </section>
    </dialog>
  );
}
