import { useState, type FormEvent } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { LogIn } from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { LogoMark } from '../components/Logo';

export default function Login() {
  const { user, login } = useAuth();
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [email, setEmail] = useState('');
  const [pw, setPw] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const next = sp.get('next') && sp.get('next')!.startsWith('/') ? sp.get('next')! : '/alerts';
  if (user) return <Navigate to={next} replace />;
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setErr(null); setBusy(true);
    try { await login(email.trim(), pw); nav(next, { replace: true }); }
    catch (x) { setErr(x instanceof Error ? x.message : 'Sign-in failed'); }
    finally { setBusy(false); }
  };
  return (
    <div className="flex min-h-[70vh] items-center justify-center bg-gradient-to-b from-brand-soft to-white px-4 py-12">
      <form onSubmit={submit} className="card w-full max-w-md p-8" aria-labelledby="login-h">
        <div className="flex flex-col items-center text-center"><LogoMark size={52} /><h1 id="login-h" className="mt-4 text-2xl font-extrabold text-brand-dark">Official sign-in</h1><p className="mt-1 text-sm text-ink-soft">For authorised officials reviewing and dispatching alerts.</p></div>
        <div className="mt-6 space-y-4">
          <div><label htmlFor="email" className="mb-1 block text-sm font-semibold">Email</label><input id="email" type="email" autoComplete="username" required className="input" value={email} onChange={(e) => setEmail(e.target.value)} /></div>
          <div><label htmlFor="pw" className="mb-1 block text-sm font-semibold">Password</label><input id="pw" type="password" autoComplete="current-password" required className="input" value={pw} onChange={(e) => setPw(e.target.value)} /></div>
          {err && <p role="alert" className="rounded-lg bg-warn-tint px-3 py-2 text-sm text-[#8E2A0B]">{err}</p>}
          <button type="submit" className="btn-primary w-full" disabled={busy}><LogIn className="h-4 w-4" aria-hidden />{busy ? 'Signing in...' : 'Sign in'}</button>
        </div>
      </form>
    </div>
  );
}
