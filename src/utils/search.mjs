function parseQuery(query) {
  const types = [],
    topics = [];
  const text = query
    .toLowerCase()
    .replace(/\b(type|topic):([\w-]+)/g, (_, key, value) => {
      (key === 'type' ? types : topics).push(
        value === 'embodied' ? 'embodied-ai' : value,
      );
      return '';
    })
    .trim();
  const words = text.split(/\s+/).filter(Boolean);
  return { types, topics, words };
}
export function titleSearchSources(query) {
  const { types } = parseQuery(query);
  const active = Boolean(query.trim());
  return {
    site: active && (!types.length || types.some((type) => type !== 'radar')),
    radar: active && (!types.length || types.includes('radar')),
  };
}
export function searchEntries(entries, query) {
  const { types, topics, words } = parseQuery(query);
  return entries
    .filter(
      (e) =>
        (!types.length || types.includes(e.type)) &&
        (!topics.length || topics.includes(e.topic)) &&
        words.every((w) =>
          [e.title, e.description, ...(e.tags || [])]
            .join(' ')
            .toLowerCase()
            .includes(w),
        ),
    )
    .slice(0, 40);
}
export function searchGroup(type) {
  return ['project', 'lab'].includes(type)
    ? 'BUILD'
    : ['radar', 'radar-digest'].includes(type)
      ? 'DISCOVER'
      : type === 'learning'
        ? 'DISCOVER'
        : 'WRITING';
}
