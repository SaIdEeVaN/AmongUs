import React, { Component } from 'react';

interface Props {
  children: React.ReactNode;
}

interface State {
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error) {
    console.error('Screen render error:', error);
  }

  render() {
    if (!this.state.error) return this.props.children;
    const inTour = (() => {
      try {
        return Boolean(sessionStorage.getItem('amongus.preview'));
      } catch {
        return false;
      }
    })();

    return (
      <main className="grid min-h-screen place-items-center bg-[#0B0F1A] p-6 text-center text-[#E2E8F0]">
        <div className="hud-panel-red max-w-md rounded-2xl p-8">
          <div className="font-heading text-xs font-bold uppercase tracking-[0.24em] text-[#FF6B6B]">
            Signal Lost
          </div>
          <h1 className="font-display game-title-stroke mt-2 text-5xl uppercase tracking-wider text-white">
            Something Broke
          </h1>
          <p className="mt-3 text-sm font-semibold text-[#94A3B8]">
            This screen encountered an unexpected error. Your progress on the server is safe — reload to reconnect.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="font-heading rounded-xl border-2 border-[#070A12] bg-[#FF3B3B] px-5 py-2.5 text-xs font-bold uppercase tracking-wider text-white shadow-[0_4px_0_#7F1D1D]"
            >
              Reload
            </button>
            {inTour && (
              <button
                type="button"
                onClick={() => {
                  try {
                    sessionStorage.removeItem('amongus.preview');
                  } catch {
                    /* ignore */
                  }
                  window.location.assign('/');
                }}
                className="font-heading rounded-xl border-2 border-[#00E5FF] bg-[#151C2B] px-5 py-2.5 text-xs font-bold uppercase tracking-wider text-[#00E5FF]"
              >
                Leave Tour
              </button>
            )}
          </div>
        </div>
      </main>
    );
  }
}
