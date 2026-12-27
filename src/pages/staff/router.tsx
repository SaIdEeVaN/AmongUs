import React from 'react';
import { Link as RouterLink, useLocation, useNavigate } from 'react-router-dom';

export function navigate(to: string, opts?: { replace?: boolean }) {
  window.location.assign(to);
  void opts;
}

export function useRoute() {
  const loc = useLocation();
  return loc.pathname.replace(/\/+$/, '') || '/';
}

export function Link({ to, children, className, onClick, ...rest }: any) {
  const nav = useNavigate();
  if (/^\/(admin|mod|projector|lab)(\/|\?|$)/.test(to)) {
    return (
      <a href={to} className={className} onClick={onClick} {...rest}>
        {children}
      </a>
    );
  }
  return (
    <RouterLink
      to={to}
      className={className}
      onClick={(e: React.MouseEvent) => {
        onClick?.(e);
        if (!e.defaultPrevented && (e.metaKey || e.ctrlKey)) {
          e.preventDefault();
          nav(to);
        }
      }}
      {...rest}
    >
      {children}
    </RouterLink>
  );
}
