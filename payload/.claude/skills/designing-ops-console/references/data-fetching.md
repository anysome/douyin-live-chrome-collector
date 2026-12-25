# Ops Console Data Fetching Patterns

Full `@tanstack/react-query` + `@tanstack/react-table` + `nanostores` data patterns for the ops console. Grounded in the frp-panel reference implementation. The SKILL.md carries a short index; this file holds the complete snippets.

## Query

```tsx
const { data, isLoading } = useQuery({
  queryKey: ["resourceList", { pageIndex, pageSize, keyword, triggerRefetch }],
  queryFn: async () => listResource({ page: pageIndex + 1, pageSize, keyword }),
  placeholderData: keepPreviousData,
});
```

## Mutation with Refetch Trigger

```tsx
// 全局 refetch 触发器（nanostores atom）
const $refetchTrigger = atom<number>(0);

const mutation = useMutation({
  mutationFn: deleteResource,
  onSuccess: () => {
    toast(t("resource.delete.success"));
    $refetchTrigger.set(Math.random());
  },
  onError: (e) => {
    toast(t("resource.delete.failed"), { description: e.message });
    $refetchTrigger.set(Math.random());
  },
});
```

## Server-Side Pagination Table

```tsx
const table = useReactTable({
  data: dataQuery.data?.items ?? [],
  pageCount: Math.ceil((dataQuery.data?.total ?? 0) / pageSize),
  columns,
  getCoreRowModel: getCoreRowModel(),
  getPaginationRowModel: getPaginationRowModel(),
  manualPagination: true,
  onPaginationChange: setPagination,
  state: { sorting, pagination, columnFilters },
});
```
