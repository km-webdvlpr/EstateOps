import React from "react";

type Props = { children: React.ReactNode };
type State = { hasError: boolean; message?: string };

export class ErrorBoundary extends React.Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(error: unknown): State {
    const msg = error instanceof Error ? error.message : "Unknown error";
    return { hasError: true, message: msg };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center p-6">
          <div className="max-w-lg w-full rounded-2xl border border-neutral-800 bg-neutral-900 p-6">
            <div className="text-xl font-semibold">Something broke</div>
            <div className="mt-2 text-neutral-300">{this.state.message}</div>
            <button
              className="mt-4 px-4 py-2 rounded-xl bg-neutral-100 text-neutral-900 font-semibold"
              onClick={() => window.location.reload()}
            >
              Reload
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
