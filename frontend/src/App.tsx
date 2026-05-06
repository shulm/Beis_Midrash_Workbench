import { FormEvent, MouseEvent as ReactMouseEvent, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  FileJson,
  Link2,
  Loader2,
  MessageSquareOff,
  NotebookText,
  Plus,
  Save,
  Search,
  Star,
  Trash2,
  X,
} from "lucide-react";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

type Work = {
  id: number;
  title: string;
  he_title: string;
  categories?: string[];
  segment_count?: number;
};

type CommentaryAnchor = {
  id: number;
  base_ref: string;
  commentator: string;
  marker_order: string;
  label: string;
  resolved_ref: string | null;
  resolved_segment_id: number | null;
  status: string;
  source: string;
};

type Segment = {
  id: number;
  work_id: number;
  ref: string;
  he_ref: string;
  section_path: string;
  path_key?: string;
  segment_order: number;
  text: string;
  commentary_anchors?: CommentaryAnchor[];
};

type SectionNode = {
  id: number;
  work_id: number;
  parent_id: number | null;
  kind: string;
  title: string;
  he_title: string;
  path: (string | number)[];
  depth: number;
  sort_order: number;
  first_segment_order: number;
  segment_count: number;
  children: SectionNode[];
};

type SegmentResponse = {
  work: Work;
  segments: Segment[];
  offset: number;
  limit: number;
  total: number;
  section: SectionNode | null;
};

type SearchResult = Segment & {
  work_title: string;
  work_he_title: string;
};

type LinkItem = {
  id: number;
  source_ref: string;
  target_ref: string;
  other_ref: string;
  link_type: string;
  link_source: string;
  status: string;
};

type LinkResponse = {
  ref: string;
  count: number;
  links: LinkItem[];
};

type CommentaryGroupItem = {
  ref: string;
  he_ref: string;
  work_title: string;
  relation: string;
  status: string;
  text_preview: string;
  can_open: boolean;
  role?: string;
  marker?: {
    commentator: string;
    order: string;
    label: string | null;
    status: string;
  };
};

type CommentaryGroup = {
  key: string;
  title: string;
  items: CommentaryGroupItem[];
};

type CommentaryGroupsResponse = {
  base_ref: string;
  groups: CommentaryGroup[];
  diagnostics: {
    requested_ref: string;
    normalized_ref: string;
    unresolved_markers: unknown[];
    missing_refs: string[];
  };
};

type Note = {
  id: number;
  ref: string | null;
  sugya_id?: number | null;
  note_type?: string;
  title: string;
  body: string;
  tags: string;
  created_at: string;
  updated_at: string;
};

type LibraryNode = {
  id: number | null;
  title: string;
  he_title: string;
  path: string[];
  children: LibraryNode[];
  works: Work[];
};

type SectionList = { work: Work; sections: SectionNode[]; flat_sections: SectionNode[] };

type CommentaryPayload = Segment & {
  work_title: string;
  work_he_title: string;
  commentator: string;
  order: string;
  anchor: {
    id: number;
    base_ref: string;
    commentator: string;
    marker_order: string;
    label: string;
    status: string;
    source: string;
  };
};

type FocusedCommentary = {
  loading: boolean;
  commentator: string;
  order: string;
  baseRef: string;
  data?: CommentaryPayload;
  error?: string;
};

type Preview = {
  ref: string;
  he_ref: string;
  work_title: string;
  text_preview: string;
  exists: boolean;
  warnings: string[];
};

type RecentRef = {
  ref: string;
  he_ref: string;
  work_title: string;
  last_opened_at: string;
};

type Favorite = {
  ref: string;
  title: string;
  created_at: string;
};

type SugyaSource = {
  id: number;
  sugya_id: number;
  ref: string;
  he_ref: string;
  work_title: string;
  relation: string;
  order_index: number;
  added_at: string;
};

type Sugya = {
  id: number;
  title: string;
  description: string;
  root_ref: string;
  tags: string;
  created_at: string;
  updated_at: string;
  sources?: SugyaSource[];
};

type WorkspaceTab = {
  id: string;
  type: "reader" | "search" | "sugya" | "note";
  title: string;
  ref?: string;
  workId?: number;
  sectionId?: number;
  query?: string;
  scrollTop?: number;
  sidebarMode?: string;
};

type PreviewState = {
  ref: string;
  x: number;
  y: number;
  relation?: string;
  loading: boolean;
  data?: Preview;
  error?: string;
};

function apiUrl(path: string) {
  return `${API_BASE}${path}`;
}

async function fetchJson<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(apiUrl(path), {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json() as Promise<T>;
}

const SESSION_KEY = "sefaria-workbench-session-v2";
const DRAFT_KEY = "sefaria-workbench-note-draft-v1";
const EXPANDED_TREE_KEY = "sefaria-workbench-expanded-tree-v1";
const ALLOWED_TAGS = new Set(["B", "BR", "I", "SMALL", "EM", "STRONG", "SPAN", "SUP"]);
const ALLOWED_ATTRS = new Set([
  "data-commentator",
  "data-label",
  "data-order",
  "data-marker",
  "data-testid",
  "title",
  "class",
]);

function newId(prefix: string) {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

function readerTab(title = "טאב חדש"): WorkspaceTab {
  return { id: newId("tab"), type: "reader", title };
}

function loadStoredSession(): { tabs: WorkspaceTab[]; activeTabId: string | null } {
  try {
    const parsed = JSON.parse(localStorage.getItem(SESSION_KEY) || "{}");
    if (Array.isArray(parsed.tabs) && parsed.tabs.length > 0) {
      return { tabs: parsed.tabs, activeTabId: parsed.activeTabId ?? parsed.tabs[0].id };
    }
  } catch {
    // Ignore corrupt UI state and start cleanly.
  }
  const tab = readerTab("טקסט");
  return { tabs: [tab], activeTabId: tab.id };
}

function previewSnippet(text: string, limit = 160) {
  const plain = text.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
  return plain.length > limit ? `${plain.slice(0, limit).trim()}…` : plain;
}

function renderSegmentHtml(raw: string, anchors: CommentaryAnchor[] = []): string {
  const parser = new DOMParser();
  const doc = parser.parseFromString(`<div>${raw}</div>`, "text/html");
  const wrapper = doc.body.firstElementChild as HTMLElement;
  const anchorByMarker = new Map(
    anchors.map((anchor) => [`${anchor.commentator}::${anchor.marker_order}`, anchor])
  );

  const transform = (node: Element) => {
    [...node.children].forEach((child) => {
      transform(child);
      if (child.tagName === "I" && child.hasAttribute("data-commentator") && child.hasAttribute("data-order")) {
        const commentator = child.getAttribute("data-commentator") ?? "";
        const order = child.getAttribute("data-order") ?? "";
        const label = child.getAttribute("data-label") ?? shortMarkerLabel(commentator, order);
        const anchor = anchorByMarker.get(`${commentator}::${order}`);
        const sup = doc.createElement("sup");
        sup.className = "comment-marker";
        sup.setAttribute("data-testid", "commentary-marker");
        sup.setAttribute("data-marker", "1");
        sup.setAttribute("data-commentator", commentator);
        sup.setAttribute("data-order", order);
        sup.setAttribute("data-preview-kind", "commentary-marker");
        if (anchor?.resolved_ref) {
          sup.setAttribute("data-preview-ref", anchor.resolved_ref);
        }
        sup.title = `${commentator} ${order}`;
        sup.textContent = label;
        child.replaceWith(sup);
        return;
      }
      if (!ALLOWED_TAGS.has(child.tagName)) {
        child.replaceWith(document.createTextNode(child.textContent ?? ""));
        return;
      }
      [...child.attributes].forEach((attr) => {
        if (!ALLOWED_ATTRS.has(attr.name)) {
          child.removeAttribute(attr.name);
        }
      });
    });
  };

  transform(wrapper);
  return wrapper.innerHTML;
}

function shortMarkerLabel(commentator: string, order: string) {
  const labels: Record<string, string> = {
    Rashi: "רש״י",
    Tosafot: "תוס׳",
    "Magen Avraham": "מ״א",
    "Turei Zahav": "ט״ז",
    Taz: "ט״ז",
    "Ba'er Hetev": "בה״ט",
    "Be'er HaGolah": "באה״ג",
    "Mishnah Berurah": "מ״ב",
    "Beit_Yosef": "ב״י",
    "Beit Yosef": "ב״י",
    Bach: "ב״ח",
    Prisha: "פרישה",
    Drisha: "דרישה",
  };
  return labels[commentator] ?? order;
}

function displayTitle(work: Work | null | undefined): string {
  if (!work) return "";
  return work.he_title || work.title;
}

function displayNode(node: LibraryNode): string {
  return node.he_title || node.title;
}

function displaySection(section: SectionNode | null | undefined): string {
  if (!section) return "";
  if (section.kind === "part") return section.he_title || section.title;
  if (section.kind === "daf") return section.he_title || `דף ${section.title.replace(/^Daf /, "")}`;
  if (section.kind === "intro") return section.he_title || section.title;
  return section.he_title || `סימן ${section.title}`;
}

function flattenWorks(node: LibraryNode, acc: Work[] = []): Work[] {
  node.works.forEach((work) => acc.push(work));
  node.children.forEach((child) => flattenWorks(child, acc));
  return acc;
}

function flattenSections(nodes: SectionNode[], acc: SectionNode[] = []): SectionNode[] {
  nodes.forEach((node) => {
    acc.push(node);
    flattenSections(node.children, acc);
  });
  return acc;
}

function isPrefix(prefix: (string | number)[], full: (string | number)[]) {
  return prefix.length <= full.length && prefix.every((part, index) => String(part) === String(full[index]));
}

function chooseSection(roots: SectionNode[], targetPath?: (string | number)[]): SectionNode | null {
  const flat = flattenSections(roots).filter((section) => section.children.length === 0 || section.depth > 1);
  if (targetPath?.length) {
    const matches = flat
      .filter((section) => isPrefix(section.path, targetPath))
      .sort((a, b) => b.path.length - a.path.length);
    if (matches[0]) return matches[0];
  }
  const firstPart = roots.find((section) => section.children.length > 0);
  if (firstPart?.children[0]) return firstPart.children[0];
  return roots[0] ?? null;
}

function pathFromSegment(segment: Segment): (string | number)[] {
  try {
    const parsed = JSON.parse(segment.section_path || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function CategoryTree(props: {
  node: LibraryNode;
  depth: number;
  selectedWorkId: number | null;
  onPick: (work: Work) => void;
  expandedKeys: Set<string>;
  onToggle: (key: string) => void;
}) {
  const { node, depth, selectedWorkId, onPick, expandedKeys, onToggle } = props;
  const nodeKey = node.path.join("/") || node.title || "root";
  const open = depth < 1 || expandedKeys.has(nodeKey);

  return (
    <div className="cat-node" style={{ paddingInlineStart: depth === 0 ? 0 : 10 }}>
      {node.title && (
        <button className="cat-toggle" onClick={() => onToggle(nodeKey)}>
          {open ? <ChevronDown size={14} /> : <ChevronLeft size={14} />}
          <span>{displayNode(node)}</span>
        </button>
      )}
      {open && (
        <div className="cat-body">
          {node.works.map((work) => (
            <button
              key={work.id}
              className={`work-button ${selectedWorkId === work.id ? "active" : ""}`}
              onClick={() => onPick(work)}
              title={work.title}
            >
              <span>{displayTitle(work)}</span>
              <small>{work.segment_count ?? 0}</small>
            </button>
          ))}
          {node.children.map((child) => (
            <CategoryTree
              key={`${child.id}-${child.title}`}
              node={child}
              depth={depth + 1}
              selectedWorkId={selectedWorkId}
              onPick={onPick}
              expandedKeys={expandedKeys}
              onToggle={onToggle}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export function App() {
  const initialSession = useMemo(() => loadStoredSession(), []);
  const [libraryTree, setLibraryTree] = useState<LibraryNode | null>(null);
  const [allWorks, setAllWorks] = useState<Work[]>([]);
  const [selectedWork, setSelectedWork] = useState<Work | null>(null);

  const [sectionRoots, setSectionRoots] = useState<SectionNode[]>([]);
  const [flatSections, setFlatSections] = useState<SectionNode[]>([]);
  const [activePart, setActivePart] = useState<SectionNode | null>(null);
  const [activeSection, setActiveSection] = useState<SectionNode | null>(null);

  const [segments, setSegments] = useState<Segment[]>([]);
  const [totalSegments, setTotalSegments] = useState(0);

  const [selectedSegment, setSelectedSegment] = useState<Segment | SearchResult | null>(null);
  const [links, setLinks] = useState<LinkItem[]>([]);
  const [commentaryGroups, setCommentaryGroups] = useState<CommentaryGroup[]>([]);
  const [commentaryDiagnostics, setCommentaryDiagnostics] = useState<CommentaryGroupsResponse["diagnostics"] | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [focusedCommentary, setFocusedCommentary] = useState<FocusedCommentary | null>(null);

  const [query, setQuery] = useState("");
  const [workQuery, setWorkQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);

  const [noteBody, setNoteBody] = useState("");
  const [noteTitle, setNoteTitle] = useState("");
  const [editingNoteId, setEditingNoteId] = useState<number | null>(null);

  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [tabs, setTabs] = useState<WorkspaceTab[]>(initialSession.tabs);
  const [activeTabId, setActiveTabId] = useState(initialSession.activeTabId ?? initialSession.tabs[0]?.id ?? "");
  const [recentRefs, setRecentRefs] = useState<RecentRef[]>([]);
  const [favorites, setFavorites] = useState<Favorite[]>([]);
  const [historyBack, setHistoryBack] = useState<string[]>([]);
  const [historyForward, setHistoryForward] = useState<string[]>([]);
  const [expandedTreeKeys, setExpandedTreeKeys] = useState<Set<string>>(() => {
    try {
      return new Set(JSON.parse(localStorage.getItem(EXPANDED_TREE_KEY) || "[]"));
    } catch {
      return new Set();
    }
  });
  const [previewState, setPreviewState] = useState<PreviewState | null>(null);
  const [previewCache, setPreviewCache] = useState<Record<string, Preview>>({});
  const [commentaryGroupCache, setCommentaryGroupCache] = useState<Record<string, CommentaryGroupsResponse>>({});
  const [collapsedGroups, setCollapsedGroups] = useState<Set<string>>(new Set());
  const [expandedCommentaryRefs, setExpandedCommentaryRefs] = useState<Set<string>>(new Set());
  const [sugyot, setSugyot] = useState<Sugya[]>([]);
  const [activeSugyaId, setActiveSugyaId] = useState<number | null>(null);
  const [sugyaTitle, setSugyaTitle] = useState("");
  const [sugyaExportPath, setSugyaExportPath] = useState("");
  const [dailyNoteMode, setDailyNoteMode] = useState(false);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");

  const segmentsBoxRef = useRef<HTMLDivElement>(null);
  const focusedCommentaryRef = useRef<HTMLDivElement>(null);
  const previewTimerRef = useRef<number | null>(null);
  const pendingCommentaryFocusRef = useRef<string | null>(null);
  const searchModeRef = useRef(false);

  const filteredTree = useMemo(() => {
    const q = workQuery.trim().toLowerCase();
    if (!libraryTree || !q) return libraryTree;
    const filterNode = (node: LibraryNode): LibraryNode | null => {
      const works = node.works.filter((work) => `${work.title} ${work.he_title}`.toLowerCase().includes(q));
      const children = node.children.map(filterNode).filter((child): child is LibraryNode => child !== null);
      if (works.length === 0 && children.length === 0) return null;
      return { ...node, works, children };
    };
    return filterNode(libraryTree);
  }, [libraryTree, workQuery]);

  const partSections = useMemo(() => sectionRoots.filter((section) => section.kind === "part"), [sectionRoots]);
  const sectionOptions = useMemo(() => {
    if (activePart?.children.length) return activePart.children;
    if (partSections.length > 0) return activePart?.children ?? [];
    return sectionRoots;
  }, [activePart, partSections.length, sectionRoots]);
  const activeTab = useMemo(() => tabs.find((tab) => tab.id === activeTabId) ?? tabs[0], [activeTabId, tabs]);
  const activeSugya = useMemo(
    () => (activeSugyaId !== null ? sugyot.find((sugya) => sugya.id === activeSugyaId) ?? null : sugyot[0] ?? null),
    [activeSugyaId, sugyot]
  );

  useEffect(() => {
    if (!focusedCommentary?.data && !focusedCommentary?.loading) return;
    window.setTimeout(() => {
      focusedCommentaryRef.current?.scrollIntoView({ block: "center", behavior: "auto" });
    }, 0);
  }, [focusedCommentary?.data, focusedCommentary?.loading]);

  useEffect(() => {
    const ref = pendingCommentaryFocusRef.current;
    if (!ref || !expandedCommentaryRefs.has(ref)) return;
    const card = [...document.querySelectorAll<HTMLElement>("[data-commentary-ref]")].find(
      (element) => element.dataset.commentaryRef === ref
    );
    if (!card) return;
    card.scrollIntoView({ block: "start", behavior: "auto" });
    pendingCommentaryFocusRef.current = null;
  }, [commentaryGroups, expandedCommentaryRefs]);

  useEffect(() => {
    localStorage.setItem(SESSION_KEY, JSON.stringify({ tabs, activeTabId }));
  }, [tabs, activeTabId]);

  useEffect(() => {
    localStorage.setItem(EXPANDED_TREE_KEY, JSON.stringify([...expandedTreeKeys]));
  }, [expandedTreeKeys]);

  useEffect(() => {
    try {
      const draft = JSON.parse(localStorage.getItem(DRAFT_KEY) || "{}");
      setNoteTitle(draft.title || "");
      setNoteBody(draft.body || "");
    } catch {
      // Drafts are a convenience; corrupt data should never block the reader.
    }
  }, []);

  useEffect(() => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify({ title: noteTitle, body: noteBody }));
  }, [noteTitle, noteBody]);

  useEffect(() => {
    Promise.all([
      fetchJson<RecentRef[]>("/api/recent-refs").then(setRecentRefs).catch(() => setRecentRefs([])),
      fetchJson<Favorite[]>("/api/favorites").then(setFavorites).catch(() => setFavorites([])),
      fetchJson<Sugya[]>("/api/sugyot").then((items) => {
        setSugyot(items);
        setActiveSugyaId((current) => current ?? items[0]?.id ?? null);
      }).catch(() => setSugyot([])),
    ]).catch(() => undefined);
  }, []);

  useEffect(() => {
    const refParam = new URLSearchParams(window.location.search).get("ref");
    fetchJson<LibraryNode>("/api/library")
      .then((data) => {
        setLibraryTree(data);
        const works = flattenWorks(data);
        setAllWorks(works);
        if (refParam) {
          openRef(refParam, works);
          return;
        }
        const restored = initialSession.tabs.find((tab) => tab.id === initialSession.activeTabId) ?? initialSession.tabs[0];
        if (restored?.ref) {
          openRef(restored.ref, works);
          return;
        }
        if (restored?.workId) {
          const work = works.find((candidate) => candidate.id === restored.workId);
          if (work) {
            openWork(work, { sectionId: restored.sectionId, preserveSelection: true, auto: true });
            return;
          }
        }
        const preferred =
          works.find((work) => work.title === "Shulchan Arukh, Orach Chayim") ??
          works.find((work) => work.title === "Berakhot") ??
          works[0] ??
          null;
        if (preferred) openWork(preferred, { auto: true });
      })
      .catch((error) => setMessage(error.message));
  }, []);

  function updateTab(tabId: string | undefined, patch: Partial<WorkspaceTab>) {
    if (!tabId) return;
    setTabs((current) => current.map((tab) => (tab.id === tabId ? { ...tab, ...patch } : tab)));
  }

  function updateActiveTab(patch: Partial<WorkspaceTab>) {
    updateTab(activeTabId, patch);
  }

  function createTab(type: WorkspaceTab["type"] = "reader", title = "טאב חדש") {
    const tab: WorkspaceTab = { ...readerTab(title), type };
    setTabs((current) => [...current, tab]);
    setActiveTabId(tab.id);
    return tab;
  }

  function closeTab(tabId: string) {
    setTabs((current) => {
      if (current.length === 1) return current;
      const next = current.filter((tab) => tab.id !== tabId);
      if (activeTabId === tabId) setActiveTabId(next[0]?.id ?? "");
      return next;
    });
  }

  async function switchTab(tab: WorkspaceTab) {
    updateActiveTab({ scrollTop: segmentsBoxRef.current?.scrollTop ?? 0 });
    setActiveTabId(tab.id);
    setSearchResults([]);
    setFocusedCommentary(null);
    if (tab.type === "search") {
      setQuery(tab.query ?? "");
      if (tab.query) {
        const data = await fetchJson<SearchResult[]>(`/api/search?q=${encodeURIComponent(tab.query)}&limit=30`);
        setSearchResults(data);
      }
      return;
    }
    if (tab.ref) {
      await openRef(tab.ref, undefined, { tabId: tab.id, pushHistory: false, restoreScroll: tab.scrollTop ?? 0 });
      return;
    }
    if (tab.workId) {
      const work = allWorks.find((candidate) => candidate.id === tab.workId);
      if (work) await openWork(work, { sectionId: tab.sectionId, preserveSelection: true, tabId: tab.id });
    }
  }

  function toggleTreeKey(key: string) {
    setExpandedTreeKeys((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  async function loadWorkContext(
    work: Work,
    targetPath?: (string | number)[],
    preferredSectionId?: number,
    options: { tabId?: string; updateTab?: boolean } = {}
  ) {
    const list = await fetchJson<SectionList>(`/api/works/${work.id}/sections`);
    setSelectedWork(list.work);
    setSectionRoots(list.sections);
    setFlatSections(list.flat_sections);
    const nextSection = preferredSectionId
      ? list.flat_sections.find((section) => section.id === preferredSectionId) ?? chooseSection(list.sections, targetPath)
      : chooseSection(list.sections, targetPath);
    const nextPart =
      nextSection && nextSection.path.length > 1
        ? list.sections.find((section) => String(section.path[0]) === String(nextSection.path[0])) ?? null
        : nextSection?.kind === "part"
        ? nextSection
        : null;
    setActivePart(nextPart);
    if (nextSection) {
      await loadSection(list.work, nextSection, options);
    } else {
      setSegments([]);
      setTotalSegments(0);
      setActiveSection(null);
    }
  }

  async function openWork(
    work: Work,
    options: { sectionId?: number; preserveSelection?: boolean; tabId?: string; auto?: boolean } = {}
  ) {
    if (options.auto && searchModeRef.current) return;
    searchModeRef.current = false;
    setLoading(true);
    setMessage("");
    setSearchResults([]);
    if (!options.preserveSelection) {
      setSelectedSegment(null);
      setLinks([]);
      setCommentaryGroups([]);
      setCommentaryDiagnostics(null);
      setNotes([]);
    }
    setFocusedCommentary(null);
    updateTab(options.tabId ?? activeTabId, {
      type: "reader",
      title: displayTitle(work),
      workId: work.id,
      sectionId: options.sectionId,
    });
    try {
      await loadWorkContext(work, undefined, options.sectionId, { tabId: options.tabId });
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "שגיאה");
    } finally {
      setLoading(false);
    }
  }

  async function loadSection(work: Work, section: SectionNode, options: { tabId?: string; updateTab?: boolean } = {}) {
    setLoading(true);
    setSelectedSegment(null);
    setLinks([]);
    setCommentaryGroups([]);
    setCommentaryDiagnostics(null);
    setNotes([]);
    setFocusedCommentary(null);
    try {
      const data = await fetchJson<SegmentResponse>(
        `/api/works/${work.id}/segments?section_id=${section.id}&limit=3000`
      );
      setSegments(data.segments);
      setTotalSegments(data.total);
      setActiveSection(data.section ?? section);
      if (!searchModeRef.current && options.updateTab !== false) {
        updateTab(options.tabId ?? activeTabId, {
          type: "reader",
          title: `${displayTitle(work)} · ${displaySection(data.section ?? section)}`,
          workId: work.id,
          sectionId: (data.section ?? section).id,
          ref: undefined,
        });
      }
      segmentsBoxRef.current?.scrollTo({ top: 0 });
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "שגיאה");
    } finally {
      setLoading(false);
    }
  }

  async function loadCommentaryGroups(ref: string) {
    const cached = commentaryGroupCache[ref];
    if (cached) {
      setCommentaryGroups(cached.groups);
      setCommentaryDiagnostics(cached.diagnostics);
      return cached;
    }
    const data = await fetchJson<CommentaryGroupsResponse>(`/api/commentary?ref=${encodeURIComponent(ref)}`);
    setCommentaryGroupCache((current) => ({ ...current, [ref]: data }));
    setCommentaryGroups(data.groups);
    setCommentaryDiagnostics(data.diagnostics);
    return data;
  }

  async function selectSegment(
    segment: Segment | SearchResult,
    clearCommentary = true,
    options: { pushHistory?: boolean; tabId?: string } = {}
  ) {
    if (options.pushHistory !== false && selectedSegment?.ref && selectedSegment.ref !== segment.ref) {
      setHistoryBack((current) => [...current.slice(-49), selectedSegment.ref]);
      setHistoryForward([]);
    }
    setSelectedSegment(segment);
    setEditingNoteId(null);
    if (clearCommentary) setFocusedCommentary(null);
    updateTab(options.tabId ?? activeTabId, {
      type: "reader",
      title: segment.he_ref || segment.ref,
      ref: segment.ref,
      workId: segment.work_id,
      sectionId: activeSection?.id,
    });
    try {
      const [linkData, commentaryData, noteData] = await Promise.all([
        fetchJson<LinkResponse>(`/api/links?ref=${encodeURIComponent(segment.ref)}&limit=500`),
        loadCommentaryGroups(segment.ref),
        fetchJson<Note[]>(`/api/notes?ref=${encodeURIComponent(segment.ref)}`),
      ]);
      setLinks(linkData.links);
      setCommentaryGroups(commentaryData.groups);
      setCommentaryDiagnostics(commentaryData.diagnostics);
      setNotes(noteData);
      fetchJson<RecentRef>("/api/recent-refs", {
        method: "POST",
        body: JSON.stringify({
          ref: segment.ref,
          he_ref: segment.he_ref || segment.ref,
          work_title:
            "work_title" in segment
              ? segment.work_he_title || segment.work_title
              : selectedWork?.he_title || selectedWork?.title || "",
        }),
      })
        .then((recent) => setRecentRefs((current) => [recent, ...current.filter((item) => item.ref !== recent.ref)].slice(0, 50)))
        .catch(() => undefined);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "שגיאה");
    }
  }

  async function openRef(
    ref: string,
    worksOverride?: Work[],
    options: { tabId?: string; pushHistory?: boolean; restoreScroll?: number } = {}
  ) {
    searchModeRef.current = false;
    try {
      const segment = await fetchJson<SearchResult>(`/api/ref?ref=${encodeURIComponent(ref)}`);
      const works = worksOverride ?? allWorks;
      const work = works.find((candidate) => candidate.id === segment.work_id);
      if (work) {
        await loadWorkContext(work, pathFromSegment(segment), undefined, { tabId: options.tabId, updateTab: false });
      }
      await selectSegment(segment, true, { tabId: options.tabId, pushHistory: options.pushHistory });
      setSearchResults([]);
      if (options.restoreScroll) {
        window.setTimeout(() => segmentsBoxRef.current?.scrollTo({ top: options.restoreScroll }), 0);
      }
    } catch {
      setMessage(`המקור לא יובא עדיין: ${ref}`);
    }
  }

  async function openRefInNewTab(ref: string) {
    const tab = createTab("reader", ref);
    await openRef(ref, undefined, { tabId: tab.id, pushHistory: false });
  }

  async function submitSearch(event: FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    searchModeRef.current = true;
    setLoading(true);
    updateActiveTab({ type: "search", title: `חיפוש: ${query}`, query, ref: undefined });
    setSearchResults([]);
    try {
      const data = await fetchJson<SearchResult[]>(`/api/search?q=${encodeURIComponent(query)}&limit=30`);
      setSearchResults(data);
      updateActiveTab({ type: "search", title: `חיפוש: ${query}`, query, ref: undefined });
      setSelectedSegment(null);
      setLinks([]);
      setCommentaryGroups([]);
      setCommentaryDiagnostics(null);
      setNotes([]);
      setFocusedCommentary(null);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "שגיאה");
    } finally {
      setLoading(false);
    }
  }

  async function submitNote(event: FormEvent) {
    event.preventDefault();
    const ref = dailyNoteMode ? null : selectedSegment?.ref ?? null;
    if ((!ref && !dailyNoteMode) || !noteBody.trim()) return;
    setSaveState("saving");
    const now = new Date().toISOString();
    const temporaryId = -Date.now();
    const payload = {
      ref,
      title: noteTitle,
      body: noteBody,
      tags: "",
      note_type: dailyNoteMode ? "daily" : "source",
    };
    const optimisticNote: Note = {
      id: editingNoteId ?? temporaryId,
      ref,
      title: noteTitle,
      body: noteBody,
      tags: "",
      note_type: dailyNoteMode ? "daily" : "source",
      created_at: now,
      updated_at: now,
    };
    setNotes((current) =>
      editingNoteId
        ? current.map((item) => (item.id === editingNoteId ? optimisticNote : item))
        : [optimisticNote, ...current]
    );
    try {
      const note = await fetchJson<Note>(editingNoteId ? `/api/notes/${editingNoteId}` : "/api/notes", {
        method: editingNoteId ? "PATCH" : "POST",
        body: JSON.stringify(payload),
      });
      setNotes((current) =>
        editingNoteId
          ? current.map((item) => (item.id === note.id || item.id === temporaryId ? note : item))
          : current.map((item) => (item.id === temporaryId ? note : item))
      );
      setNoteBody("");
      setNoteTitle("");
      setEditingNoteId(null);
      setSaveState("saved");
      window.setTimeout(() => setSaveState("idle"), 1200);
    } catch (error) {
      setNotes((current) =>
        editingNoteId ? current.map((item) => (item.id === optimisticNote.id ? { ...item, ...optimisticNote } : item)) : current.filter((item) => item.id !== temporaryId)
      );
      setSaveState("idle");
      setMessage(error instanceof Error ? error.message : "שגיאה בשמירת ההערה");
    }
  }

  async function deleteNote(note: Note) {
    if (!window.confirm("למחוק את ההערה?")) return;
    await fetchJson<{ ok: boolean }>(`/api/notes/${note.id}`, { method: "DELETE" });
    setNotes((current) => current.filter((item) => item.id !== note.id));
  }

  async function focusCommentary(segment: Segment | SearchResult, commentator: string, order: string) {
    setFocusedCommentary({ loading: true, commentator, order, baseRef: segment.ref });
    try {
      const data = await fetchJson<CommentaryPayload>(
        `/api/commentary?base_ref=${encodeURIComponent(segment.ref)}` +
          `&commentator=${encodeURIComponent(commentator)}&order=${encodeURIComponent(order)}`
      );
      setFocusedCommentary({ loading: false, commentator, order, baseRef: segment.ref, data });
    } catch (error) {
      setFocusedCommentary({
        loading: false,
        commentator,
        order,
        baseRef: segment.ref,
        error: error instanceof Error ? error.message : "שגיאה",
      });
    }
  }

  async function focusCommentaryPanelItem(segment: Segment | SearchResult, commentator: string, order: string) {
    const anchor = (segment.commentary_anchors ?? []).find(
      (item) => item.commentator === commentator && String(item.marker_order) === String(order)
    );
    await selectSegment(segment, false);
    if (anchor?.resolved_ref) {
      pendingCommentaryFocusRef.current = anchor.resolved_ref;
      setExpandedCommentaryRefs((current) => new Set(current).add(anchor.resolved_ref!));
      return;
    }
    await focusCommentary(segment, commentator, order);
  }

  function showPreview(ref: string, event: ReactMouseEvent<HTMLElement>, relation?: string) {
    if (!ref) return;
    if (previewTimerRef.current) window.clearTimeout(previewTimerRef.current);
    const rect = event.currentTarget.getBoundingClientRect();
    const x = Math.min(window.innerWidth - 340, Math.max(16, rect.left + rect.width / 2 - 170));
    const y = Math.min(window.innerHeight - 240, Math.max(16, rect.bottom + 8));
    const cached = previewCache[ref];
    setPreviewState({ ref, x, y, relation, loading: !cached, data: cached });
    if (cached) return;
    previewTimerRef.current = window.setTimeout(() => {
      fetchJson<Preview>(`/api/preview?ref=${encodeURIComponent(ref)}`)
        .then((data) => {
          setPreviewCache((current) => ({ ...current, [ref]: data }));
          setPreviewState((current) =>
            current?.ref === ref ? { ref, x, y, relation, loading: false, data } : current
          );
        })
        .catch((error) => {
          setPreviewState((current) =>
            current?.ref === ref
              ? { ref, x, y, relation, loading: false, error: error instanceof Error ? error.message : "שגיאה" }
              : current
          );
        });
    }, 180);
  }

  function hidePreview() {
    if (previewTimerRef.current) window.clearTimeout(previewTimerRef.current);
    window.setTimeout(() => {
      setPreviewState((current) => (current?.loading ? current : null));
    }, 120);
  }

  async function goBack() {
    const ref = historyBack[historyBack.length - 1];
    if (!ref || !selectedSegment?.ref) return;
    setHistoryBack((current) => current.slice(0, -1));
    setHistoryForward((current) => [selectedSegment.ref, ...current.slice(0, 49)]);
    await openRef(ref, undefined, { pushHistory: false });
  }

  async function goForward() {
    const ref = historyForward[0];
    if (!ref || !selectedSegment?.ref) return;
    setHistoryForward((current) => current.slice(1));
    setHistoryBack((current) => [...current.slice(-49), selectedSegment.ref]);
    await openRef(ref, undefined, { pushHistory: false });
  }

  async function addFavorite(ref = selectedSegment?.ref, title = selectedSegment?.he_ref || selectedSegment?.ref) {
    if (!ref) return;
    const favorite = await fetchJson<Favorite>("/api/favorites", {
      method: "POST",
      body: JSON.stringify({ ref, title }),
    });
    setFavorites((current) => [favorite, ...current.filter((item) => item.ref !== favorite.ref)]);
  }

  async function createSugya() {
    if (!sugyaTitle.trim()) return;
    const sugya = await fetchJson<Sugya>("/api/sugyot", {
      method: "POST",
      body: JSON.stringify({
        title: sugyaTitle,
        root_ref: selectedSegment?.ref ?? "",
      }),
    });
    setSugyot((current) => [sugya, ...current]);
    setActiveSugyaId(sugya.id);
    setSugyaExportPath("");
    setSugyaTitle("");
  }

  async function refreshSugya(id = activeSugyaId) {
    if (!id) return;
    const sugya = await fetchJson<Sugya>(`/api/sugyot/${id}`);
    setSugyot((current) => current.map((item) => (item.id === sugya.id ? sugya : item)));
  }

  async function addRefToSugya(ref: string, relation = "manual") {
    if (!activeSugya?.id || !ref) return;
    await fetchJson<SugyaSource>(`/api/sugyot/${activeSugya.id}/sources`, {
      method: "POST",
      body: JSON.stringify({ ref, relation }),
    });
    await refreshSugya(activeSugya.id);
  }

  async function exportSugyaPacket() {
    if (!activeSugya?.id) return;
    const result = await fetchJson<{ ok: boolean; path: string }>(`/api/sugyot/${activeSugya.id}/export-source-packet`, {
      method: "POST",
    });
    setSugyaExportPath(result.path);
  }

  async function handleSegmentClick(segment: Segment | SearchResult, event: ReactMouseEvent<HTMLElement>) {
    const target = event.target as HTMLElement;
    const marker = target.closest<HTMLElement>('[data-preview-kind="commentary-marker"]');
    if (marker) {
      event.stopPropagation();
      if (event.detail >= 2 && marker.dataset.previewRef) {
        await openRefInNewTab(marker.dataset.previewRef);
        return;
      }
      const commentator = marker.dataset.commentator ?? "";
      const order = marker.dataset.order ?? "";
      if (!commentator || !order) return;
      await focusCommentaryPanelItem(segment, commentator, order);
      return;
    }
    selectSegment(segment);
  }

  function handleSegmentHover(segment: Segment | SearchResult, event: ReactMouseEvent<HTMLElement>) {
    const target = event.target as HTMLElement;
    const marker = target.closest<HTMLElement>('[data-preview-kind="commentary-marker"][data-preview-ref]');
    if (!marker || !event.currentTarget.contains(marker)) {
      hidePreview();
      return;
    }
    const previewRef = marker.dataset.previewRef ?? "";
    if (!previewRef) return;
    showPreview(previewRef, event, marker.dataset.commentator || "מפרש");
  }

  const showingSearch = activeTab?.type === "search";
  const readerSegments = showingSearch ? searchResults : segments;
  const displayedCommentaryGroups = [
    ...commentaryGroups,
    {
      key: "recent",
      title: "נפתחו לאחרונה",
      items: recentRefs.slice(0, 12).map((recent) => ({
        ref: recent.ref,
        he_ref: recent.he_ref,
        work_title: recent.work_title,
        relation: "recent",
        status: "recent",
        text_preview: "",
        can_open: true,
        role: "other",
      })),
    },
  ].filter((group) => group.items.length > 0);

  function toggleCommentaryGroup(key: string) {
    setCollapsedGroups((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  function toggleCommentaryCard(ref: string) {
    setExpandedCommentaryRefs((current) => {
      const next = new Set(current);
      if (next.has(ref)) next.delete(ref);
      else next.add(ref);
      return next;
    });
  }

  return (
    <main className="shell" dir="rtl" data-testid="app-shell">
      <aside className="left-panel" aria-label="ספריה" data-testid="library-panel">
        <div className="brand">
          <BookOpen size={24} />
          <div>
            <h1>בית מדרש</h1>
            <span>עבודה מקומית</span>
          </div>
        </div>

        <section className="panel-section">
          <div className="section-title">
            <BookOpen size={18} />
            <h2>ספריה</h2>
          </div>
          <input
            className="field"
            data-testid="work-search-input"
            value={workQuery}
            onChange={(event) => setWorkQuery(event.target.value)}
            placeholder="חיפוש ספר"
            aria-label="חיפוש ספר"
          />
          <div className="mini-actions">
            <button type="button" onClick={() => setExpandedTreeKeys(new Set(["Halakhah", "Responsa", "Talmud", "Tanakh"]))}>
              פתח הכל
            </button>
            <button type="button" onClick={() => setExpandedTreeKeys(new Set())}>
              סגור הכל
            </button>
          </div>
          <div className="cat-tree" data-testid="library-tree">
            {filteredTree?.children.map((child) => (
              <CategoryTree
                key={`${child.id}-${child.title}`}
                node={child}
                depth={0}
                selectedWorkId={selectedWork?.id ?? null}
                onPick={openWork}
                expandedKeys={expandedTreeKeys}
                onToggle={toggleTreeKey}
              />
            ))}
          </div>
        </section>

        <section className="panel-section" data-testid="search-panel">
          <div className="section-title">
            <Search size={18} />
            <h2>חיפוש</h2>
          </div>
          <form className="search-form" onSubmit={submitSearch} data-testid="search-form">
            <input
              className="field"
              data-testid="global-search-input"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="חפש בעברית"
              aria-label="חיפוש"
            />
            <button className="icon-button" type="submit" aria-label="חיפוש" data-testid="global-search-submit">
              <Search size={18} />
            </button>
          </form>
        </section>

        <section className="panel-section">
          <div className="section-title">
            <Star size={18} />
            <h2>מועדפים</h2>
          </div>
          <div className="compact-list" data-testid="favorites-list">
            {favorites.slice(0, 8).map((favorite) => (
              <button
                key={favorite.ref}
                className="compact-row"
                onClick={() => openRef(favorite.ref)}
                onMouseEnter={(event) => showPreview(favorite.ref, event, "מועדף")}
                onMouseLeave={hidePreview}
              >
                {favorite.title || favorite.ref}
              </button>
            ))}
            {!favorites.length && <div className="empty compact">אין מועדפים עדיין</div>}
          </div>
        </section>

        <section className="panel-section muted">
          <div className="section-title">
            <NotebookText size={18} />
            <h2>יומן</h2>
          </div>
          <div className="current-ref">נפתחו לאחרונה</div>
          <div className="compact-list" data-testid="recent-refs-list">
            {recentRefs.slice(0, 8).map((recent) => (
              <button
                key={recent.ref}
                className="compact-row"
                onClick={() => openRef(recent.ref)}
                onMouseEnter={(event) => showPreview(recent.ref, event, "נפתח לאחרונה")}
                onMouseLeave={hidePreview}
              >
                {recent.he_ref || recent.ref}
              </button>
            ))}
          </div>
          <button className="disabled-row" disabled>
            <CalendarDays size={18} />
            <span>לוח עברי later</span>
          </button>
        </section>
      </aside>

      <section className="reader-panel" aria-label="טקסט" data-testid="reader-panel">
        <div className="workspace-tabs" data-testid="workspace-tabs">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`workspace-tab ${tab.id === activeTabId ? "active" : ""}`}
              onClick={() => switchTab(tab)}
              data-testid="workspace-tab"
              data-tab-ref={tab.ref || ""}
              data-tab-type={tab.type}
            >
              <span>{tab.title || "טאב חדש"}</span>
              {tabs.length > 1 && (
                <X
                  size={14}
                  role="button"
                  aria-label="סגור"
                  onClick={(event) => {
                    event.stopPropagation();
                    closeTab(tab.id);
                  }}
                />
              )}
            </button>
          ))}
          <button className="tab-new" type="button" onClick={() => createTab()} data-testid="new-tab-button">
            <Plus size={16} />
            <span>טאב חדש</span>
          </button>
        </div>
        <header className="reader-header">
          <div>
            <p>טקסט</p>
            <h2>{showingSearch ? "תוצאות חיפוש" : selectedWork ? displayTitle(selectedWork) : "ספריה"}</h2>
          </div>
          <div className="reader-actions">
            <button className="icon-light" type="button" onClick={goBack} disabled={!historyBack.length} aria-label="חזור">
              <ArrowRight size={18} />
            </button>
            <button className="icon-light" type="button" onClick={goForward} disabled={!historyForward.length} aria-label="קדימה">
              <ArrowLeft size={18} />
            </button>
            <button
              className="icon-light"
              type="button"
              onClick={() => addFavorite()}
              disabled={!selectedSegment && !dailyNoteMode}
              aria-label="הוסף למועדפים"
            >
              <Star size={18} />
            </button>
            {loading && <Loader2 className="spin" size={22} />}
          </div>
        </header>

        {selectedWork && !showingSearch && partSections.length > 0 && (
          <div className="part-tabs" role="tablist" aria-label="חלקים">
            {partSections.map((part) => (
              <button
                key={part.id}
                className={`part-tab ${activePart?.id === part.id ? "active" : ""}`}
                onClick={() => {
                  setActivePart(part);
                  const next = part.children[0] ?? part;
                  loadSection(selectedWork, next);
                }}
              >
                {displaySection(part)}
              </button>
            ))}
          </div>
        )}

        {selectedWork && sectionOptions.length > 0 && !showingSearch && (
          <div className="section-bar">
            <select
              className="field section-select"
              value={String(activeSection?.id ?? "")}
              onChange={(event) => {
                const next = flatSections.find((section) => String(section.id) === event.target.value);
                if (next) loadSection(selectedWork, next);
              }}
              aria-label="בחירת חלק או סימן"
            >
              {sectionOptions.map((section) => (
                <option key={section.id} value={String(section.id)}>
                  {displaySection(section)}
                </option>
              ))}
            </select>
            <div className="section-chips">
              {sectionOptions.slice(0, 240).map((section) => (
                <button
                  key={section.id}
                  className={`chip ${section.id === activeSection?.id ? "active" : ""}`}
                  onClick={() => loadSection(selectedWork, section)}
                >
                  {section.kind === "daf" ? section.title.replace(/^Daf /, "") : section.title}
                </button>
              ))}
              {sectionOptions.length > 240 && <span className="chip muted">+{sectionOptions.length - 240}</span>}
            </div>
          </div>
        )}

        {message && <div className="notice">{message}</div>}

        <div className="segments" ref={segmentsBoxRef}>
          {readerSegments.map((segment) => {
            const syntheticAnchors = (segment.commentary_anchors ?? []).filter(
              (anchor) => anchor.source === "talmud_line" && anchor.resolved_ref
            );
            return (
              <article
                key={`${segment.ref}-${segment.id}`}
                data-testid="reader-segment"
                data-segment-id={String(segment.id)}
                data-ref={segment.ref}
                className={`segment ${selectedSegment?.ref === segment.ref ? "selected" : ""}`}
                onClick={(event) => handleSegmentClick(segment, event)}
                onMouseOver={(event) => handleSegmentHover(segment, event)}
                onMouseLeave={hidePreview}
              >
                <button className="segment-ref" type="button" data-testid="segment-ref">
                  {segment.he_ref || segment.ref}
                </button>
                <div className="segment-actions">
                  <button
                    type="button"
                    data-testid="segment-open-new-tab"
                    onClick={(event) => {
                      event.stopPropagation();
                      openRefInNewTab(segment.ref);
                    }}
                  >
                    טאב חדש
                  </button>
                  <button
                    type="button"
                    data-testid="segment-add-sugya"
                    onClick={(event) => {
                      event.stopPropagation();
                      addRefToSugya(segment.ref, "manual");
                    }}
                    disabled={!activeSugya}
                  >
                    הוסף לסוגיה
                  </button>
                </div>
                {"work_title" in segment && <div className="result-work">{(segment as SearchResult).work_he_title}</div>}
                <div
                  className="segment-text"
                  data-testid="segment-text"
                  dangerouslySetInnerHTML={{ __html: renderSegmentHtml(segment.text, segment.commentary_anchors ?? []) }}
                />
                {syntheticAnchors.length > 0 && (
                  <div className="synthetic-markers" aria-label="מפרשים">
                    {syntheticAnchors.map((anchor) => (
                      <button
                        key={anchor.id}
                        className="inline-marker-button"
                        data-testid="commentary-marker"
                        data-commentator={anchor.commentator}
                        data-order={anchor.marker_order}
                        data-preview-kind="commentary-marker"
                        data-preview-ref={anchor.resolved_ref || ""}
                        onClick={(event) => {
                          event.stopPropagation();
                          focusCommentaryPanelItem(segment, anchor.commentator, anchor.marker_order);
                        }}
                      >
                        {anchor.label || shortMarkerLabel(anchor.commentator, anchor.marker_order)}
                      </button>
                    ))}
                  </div>
                )}
              </article>
            );
          })}
          {!readerSegments.length && !loading && (
            <div className="empty">{showingSearch ? "לא נמצאו תוצאות" : "בחר ספר וחלק כדי להתחיל"}</div>
          )}
        </div>

        {!showingSearch && selectedWork && sectionOptions.length > 1 && activeSection && (
          <nav className="section-paging" aria-label="ניווט בין חלקים">
            {(() => {
              const idx = sectionOptions.findIndex((section) => section.id === activeSection.id);
              const prev = idx > 0 ? sectionOptions[idx - 1] : null;
              const next = idx >= 0 && idx < sectionOptions.length - 1 ? sectionOptions[idx + 1] : null;
              return (
                <>
                  <button className="page-button" disabled={!prev} onClick={() => prev && loadSection(selectedWork, prev)}>
                    הקודם {prev ? `(${displaySection(prev)})` : ""}
                  </button>
                  <span className="page-mid">
                    {displaySection(activeSection)} · {totalSegments} קטעים
                  </span>
                  <button className="page-button" disabled={!next} onClick={() => next && loadSection(selectedWork, next)}>
                    הבא {next ? `(${displaySection(next)})` : ""}
                  </button>
                </>
              );
            })()}
          </nav>
        )}
      </section>

      <aside className="right-panel" aria-label="מקורות וקישורים" data-testid="right-panel">
        <section className="panel-section" data-testid="links-panel">
          <div className="section-title">
            <Link2 size={18} />
            <h2>מקורות וקישורים</h2>
          </div>
          <div className="current-ref" data-testid="selected-ref">
            {selectedSegment?.he_ref || selectedSegment?.ref || "בחר מקור"}
          </div>
          <div className="mini-actions">
            <button type="button" onClick={() => setCollapsedGroups(new Set())}>
              פתח הכל
            </button>
            <button
              type="button"
              onClick={() => setCollapsedGroups(new Set(displayedCommentaryGroups.map((group) => group.key)))}
            >
              סגור הכל
            </button>
          </div>
          <div className="link-list" data-testid="right-links" ref={focusedCommentaryRef}>
            {selectedSegment && displayedCommentaryGroups.length === 0 && <div className="empty">לא נמצאו קישורים</div>}
            {displayedCommentaryGroups.map((group) => (
              <div className="link-group" key={group.key}>
                <button className="group-title" type="button" onClick={() => toggleCommentaryGroup(group.key)}>
                  <span>{group.title}</span>
                  <small>{group.items.length}</small>
                </button>
                {!collapsedGroups.has(group.key) &&
                  group.items.slice(0, 40).map((item) => {
                    const expanded = expandedCommentaryRefs.has(item.ref);
                    return (
                      <div
                        key={`${group.key}-${item.ref}`}
                        className={`link-card ${expanded ? "expanded" : ""}`}
                        data-testid="commentary-card"
                        data-commentary-ref={item.ref}
                        onMouseEnter={(event) => item.can_open && showPreview(item.ref, event, item.status)}
                        onMouseLeave={hidePreview}
                      >
                        <button className="link-title" onClick={() => item.can_open && openRefInNewTab(item.ref)}>
                          <span>{item.he_ref || item.work_title || item.ref}</span>
                          <small>{item.ref}</small>
                        </button>
                        <span className={`status-badge ${item.status}`}>{item.status || "unresolved"}</span>
                        {expanded && (
                          <p className="link-preview">{item.text_preview || (item.can_open ? "" : "המקור לא נפתר עדיין")}</p>
                        )}
                        <div className="link-actions">
                          <button type="button" onClick={() => toggleCommentaryCard(item.ref)}>
                            {expanded ? "כווץ" : "קרא כאן"}
                          </button>
                          <button type="button" onClick={() => openRefInNewTab(item.ref)} disabled={!item.can_open}>
                            פתח בטאב חדש
                          </button>
                          <button type="button" onClick={() => openRef(item.ref)} disabled={!item.can_open}>
                            פתח כאן
                          </button>
                          <button
                            type="button"
                            onClick={() => addRefToSugya(item.ref, item.relation === "commentary" ? "commentary" : item.status === "sefaria_original" ? "sefaria_link" : "structural_link")}
                            disabled={!activeSugya || !item.can_open}
                          >
                            הוסף לסוגיה
                          </button>
                        </div>
                      </div>
                    );
                  })}
              </div>
            ))}
            {commentaryDiagnostics && (commentaryDiagnostics.unresolved_markers.length > 0 || commentaryDiagnostics.missing_refs.length > 0) && (
              <div className="notice diagnostics" data-testid="commentary-diagnostics">
                לא נפתרו: {commentaryDiagnostics.unresolved_markers.length + commentaryDiagnostics.missing_refs.length}
              </div>
            )}
          </div>
        </section>

        <section className="panel-section" data-testid="commentary-panel">
          <div className="section-title">
            <BookOpen size={18} />
            <h2>מפרשים</h2>
          </div>
          <div className="focused-commentary" data-testid="focused-commentary">
            {!focusedCommentary && <div className="empty">בחר סימן מפרש בתוך הטקסט</div>}
            {focusedCommentary?.loading && <div className="empty">טוען…</div>}
            {focusedCommentary?.error && <div className="notice">{focusedCommentary.error}</div>}
            {focusedCommentary?.data && (
              <article className="commentary-card">
                <header>
                  <strong>{focusedCommentary.data.work_he_title || focusedCommentary.data.work_title}</strong>
                  <small>{focusedCommentary.data.anchor.status}</small>
                </header>
                <div className="current-ref">{focusedCommentary.data.he_ref || focusedCommentary.data.ref}</div>
                <div
                  className="commentary-text"
                  dangerouslySetInnerHTML={{ __html: renderSegmentHtml(focusedCommentary.data.text, focusedCommentary.data.commentary_anchors ?? []) }}
                />
                <button className="link-row" onClick={() => openRefInNewTab(focusedCommentary.data!.ref)}>
                  פתח בטאב חדש
                </button>
              </article>
            )}
          </div>
        </section>

        <section className="panel-section" data-testid="sugya-panel">
          <div className="section-title">
            <FileJson size={18} />
            <h2>סוגיות</h2>
          </div>
          <div className="notes-form">
            <input
              className="field"
              data-testid="sugya-title-input"
              value={sugyaTitle}
              onChange={(event) => setSugyaTitle(event.target.value)}
              placeholder="סוגיה חדשה"
              aria-label="סוגיה חדשה"
            />
            <button className="primary-button" type="button" onClick={createSugya} disabled={!sugyaTitle.trim()} data-testid="sugya-create">
              סוגיה חדשה
            </button>
          </div>
          {sugyot.length > 0 && (
            <select
              className="field section-select"
              value={String(activeSugya?.id ?? "")}
              onChange={(event) => setActiveSugyaId(Number(event.target.value))}
              aria-label="בחירת סוגיה"
            >
              {sugyot.map((sugya) => (
                <option key={sugya.id} value={String(sugya.id)}>
                  {sugya.title}
                </option>
              ))}
            </select>
          )}
          <div className="mini-actions">
            <button
              type="button"
              onClick={() => selectedSegment && addRefToSugya(selectedSegment.ref, "manual")}
              disabled={!selectedSegment || !activeSugya}
              data-testid="sugya-add-current"
            >
              הוסף לסוגיה
            </button>
            <button type="button" onClick={exportSugyaPacket} disabled={!activeSugya} data-testid="sugya-export">
              ייצא חבילת מקורות
            </button>
          </div>
          {activeSugya && (
            <div className="sugya-box" data-testid="sugya-sources">
              <strong>{activeSugya.title}</strong>
              <small>שורש הסוגיה: {activeSugya.root_ref || "לא נקבע"}</small>
              {(activeSugya.sources ?? []).map((source) => (
                <button key={source.id} className="compact-row" onClick={() => openRef(source.ref)}>
                  {source.he_ref || source.ref}
                  <small>{source.relation}</small>
                </button>
              ))}
            </div>
          )}
          {sugyaExportPath && <div className="notice" data-testid="sugya-export-path">{sugyaExportPath}</div>}
        </section>

        <section className="panel-section" data-testid="notes-panel">
          <div className="section-title">
            <NotebookText size={18} />
            <h2>הערות</h2>
          </div>
          <div className="mini-actions">
            <button type="button" className={!dailyNoteMode ? "active" : ""} onClick={() => setDailyNoteMode(false)}>
              הערה למקור זה
            </button>
            <button type="button" className={dailyNoteMode ? "active" : ""} onClick={() => setDailyNoteMode(true)}>
              הערה יומית
            </button>
          </div>
          <form className="notes-form" onSubmit={submitNote} data-testid="notes-form">
            <input
              className="field"
              data-testid="note-title-input"
              value={noteTitle}
              onChange={(event) => setNoteTitle(event.target.value)}
              placeholder="כותרת"
              aria-label="כותרת הערה"
              disabled={!selectedSegment && !dailyNoteMode}
            />
            <textarea
              data-testid="note-body-input"
              value={noteBody}
              onChange={(event) => setNoteBody(event.target.value)}
              placeholder="הערה"
              aria-label="גוף הערה"
              disabled={!selectedSegment && !dailyNoteMode}
            />
            <button
              className="primary-button"
              type="submit"
              disabled={(!selectedSegment && !dailyNoteMode) || !noteBody.trim()}
              data-testid="note-submit"
            >
              שמור
            </button>
          </form>
          <span className="save-state">{saveState === "saving" ? "שומר..." : saveState === "saved" ? "נשמר" : ""}</span>
          <div className="notes-list" data-testid="notes-list">
            {notes.map((note) => (
              <div className="note-row" key={note.id}>
                <strong>{note.title || "הערה"}</strong>
                <p>{note.body}</p>
                <div className="link-actions">
                  <button
                    type="button"
                    onClick={() => {
                      setEditingNoteId(note.id);
                      setNoteTitle(note.title || "");
                      setNoteBody(note.body || "");
                      setDailyNoteMode(!note.ref);
                    }}
                  >
                    ערוך
                  </button>
                  <button type="button" onClick={() => deleteNote(note)}>
                    <Trash2 size={14} />
                    מחק
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="panel-section muted">
          <div className="section-title">
            <MessageSquareOff size={18} />
            <h2>AI assistant</h2>
          </div>
          <button className="disabled-row" disabled>
            <MessageSquareOff size={18} />
            <span>disabled for now</span>
          </button>
        </section>
      </aside>
      {previewState && (
        <div
          className="preview-popover"
          data-testid="commentary-preview-popover"
          style={{ left: previewState.x, top: previewState.y }}
          onMouseEnter={() => {
            if (previewTimerRef.current) window.clearTimeout(previewTimerRef.current);
          }}
          onMouseLeave={hidePreview}
        >
          {previewState.loading && <div className="empty">טוען…</div>}
          {previewState.error && <div className="notice">{previewState.error}</div>}
          {previewState.data && (
            <>
              <header>
                <strong>{previewState.data.he_ref || previewState.data.ref}</strong>
                <small>{previewState.relation || previewState.data.work_title}</small>
              </header>
              <p>{previewState.data.exists ? previewState.data.text_preview : "המקור לא יובא עדיין."}</p>
              {previewState.data.warnings.length > 0 && <small>{previewState.data.warnings.join(", ")}</small>}
              <div className="link-actions">
                <button type="button" onClick={() => openRef(previewState.data!.ref)} disabled={!previewState.data.exists}>
                  פתח
                </button>
                <button type="button" onClick={() => openRefInNewTab(previewState.data!.ref)} disabled={!previewState.data.exists}>
                  פתח בטאב חדש
                </button>
                <button type="button" onClick={() => addRefToSugya(previewState.data!.ref, "manual")} disabled={!activeSugya || !previewState.data.exists}>
                  הוסף לסוגיה
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </main>
  );
}
