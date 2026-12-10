// "Dune (2021)". Same-named titles are common enough (remakes, reboots) that
// a bare title is ambiguous wherever there's room for only one line of text.
export function titleWithYear(item) {
  return item?.year ? `${item.title} (${item.year})` : item?.title ?? ''
}
