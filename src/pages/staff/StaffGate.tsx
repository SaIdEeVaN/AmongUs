import React, { useState } from 'react';
import { api, session, signOut, StoredStaffSession, useSession } from '@/services/liveApi';
import { Btn, Login } from './ui';

interface StaffGateProps {
  title: string;
  subtitle: string;
  roles: StoredStaffSession['role'][];
  children: (who: StoredStaffSession, signOutFn: () => void) => React.ReactNode;
}

export function StaffGate({ title, subtitle, roles, children }: StaffGateProps) {
  const who = useSession('staff');
  const [error, setError] = useState('');
  const out = () => {
    void signOut('staff');
  };

  if (!who) {
    return (
      <Login
        kicker="Staff access"
        title={title}
        subtitle={subtitle}
        error={error}
        fields={[
          ['username', 'Username (mod1..mod5, admin, mc, judge1)', 'text'],
          ['password', 'Password', 'password'],
        ]}
        onSubmit={async (v: Record<string, string>) => {
          try {
            const r = await api<StoredStaffSession>('/api/staff/login', {
              method: 'POST',
              body: { username: v.username, password: v.password },
              kind: 'login',
            });
            session.set('staff', r);
          } catch (e: any) {
            setError(e?.message || 'Sign in failed');
          }
        }}
      >
        <a href="/" className="text-center text-sm font-bold text-[#00E5FF] underline underline-offset-4">
          Back to the event
        </a>
      </Login>
    );
  }

  if (roles && !roles.includes(who.role)) {
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6 text-[#E2E8F0]">
        <h1 className="m-0 font-display text-3xl font-bold uppercase">Wrong console</h1>
        <p className="text-sm text-[#94A3B8]">
          Signed in as <b>{who.username}</b> ({who.role}). This console is reserved for {roles.join(' or ')}.
        </p>
        <Btn onClick={out}>Sign out</Btn>
      </main>
    );
  }

  return <>{children(who, out)}</>;
}
