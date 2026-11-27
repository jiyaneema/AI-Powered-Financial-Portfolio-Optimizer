import LoadingState from '../components/states/LoadingState';

/** Route-level loading UI, shown while the dashboard bundle is still streaming. */
export default function DashboardLoading() {
  return (
    <main className="px-4 py-6 sm:px-6 lg:px-10 lg:py-10">
      <div className="mx-auto flex max-w-[110rem] flex-col gap-6">
        <div className="h-8 w-48 animate-pulse rounded-full bg-edge-strong" aria-hidden="true" />
        <LoadingState />
      </div>
    </main>
  );
}
