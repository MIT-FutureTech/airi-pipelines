import { type ComponentChildren, createContext } from "preact";
import { useContext, useEffect, useState } from "preact/hooks";

const WIDTH = 320;
const GAP = 8;

interface Tip {
  title: string;
  text: string;
  anchor: DOMRect;
}

type Show = (tip: Tip | null) => void;

const TooltipContext = createContext<Show | null>(null);

/** Shows one definition at a time for the elements inside it. */
export function TooltipLayer({ children }: { children: ComponentChildren }) {
  const [tip, setTip] = useState<Tip | null>(null);
  useEffect(() => {
    if (tip === null) {
      return;
    }
    const hide = () => setTip(null);
    window.addEventListener("scroll", hide, { capture: true, passive: true });
    return () => window.removeEventListener("scroll", hide, { capture: true });
  }, [tip]);
  return (
    <TooltipContext.Provider value={setTip}>
      {children}
      {tip !== null && (
        <div class="rr-tooltip" role="tooltip" style={placement(tip.anchor)}>
          <b>{tip.title}</b>
          {tip.text}
        </div>
      )}
    </TooltipContext.Provider>
  );
}

function placement(anchor: DOMRect): Record<string, string> {
  const left = Math.max(
    GAP,
    Math.min(anchor.left, window.innerWidth - WIDTH - GAP),
  );
  const below = anchor.bottom + GAP;
  if (below + 120 < window.innerHeight) {
    return { left: `${left}px`, top: `${below}px` };
  }
  return {
    left: `${left}px`,
    bottom: `${window.innerHeight - anchor.top + GAP}px`,
  };
}

/**
 * Returns a function that gives an element the props to show a definition
 * while it is hovered or focused.
 */
export function useDefine() {
  const show = useContext(TooltipContext);
  if (show === null) {
    throw new Error("Definitions need a TooltipLayer around them");
  }
  return (title: string, text: string) => {
    const open = (event: { currentTarget: EventTarget | null }) => {
      if (event.currentTarget instanceof Element) {
        show({
          title,
          text,
          anchor: event.currentTarget.getBoundingClientRect(),
        });
      }
    };
    return {
      "aria-description": text,
      onMouseEnter: open,
      onFocus: open,
      onMouseLeave: () => show(null),
      onBlur: () => show(null),
    };
  };
}
