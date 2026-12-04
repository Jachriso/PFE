import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router";

import { authFieldErrors, login, requestPasswordReset, resetPassword, signup } from "@/api/auth";
import { ApiError } from "@/api/client";
import { keys, useMe } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Field, FormError, Input } from "@/components/ui/form";
import { homeOf } from "@/lib/roles";

function AuthShell({ title, intro, children }: { title: string; intro?: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-md px-5 pt-8 pb-16 md:pt-16">
      <h1 className="display text-[2.5rem] text-rouge">{title}</h1>
      {intro && <p className="mt-3 text-encre-douce">{intro}</p>}
      <div className="mt-8">{children}</div>
    </div>
  );
}

function generalError(error: unknown, fields: Record<string, string>) {
  if (!error) return undefined;
  if (fields.form) return fields.form;
  if (Object.keys(fields).length > 0) return undefined;
  return error instanceof ApiError ? error.message : "Une erreur est survenue.";
}

export function LoginPage() {
  const me = useMe();
  const client = useQueryClient();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);
  // The page asked before logging in, else the home page of the profile: student → Ma semaine,
  // caterer → Commandes reçues, administrator → Administration. (A page of another profile
  // sends back to one's own home: see RoleRoute.)
  const from = (location.state as { from?: string } | null)?.from;

  if (me.data) return <Navigate to={from ?? homeOf(me.data.role)} replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await login(email.trim(), password);
      // Reloads the account: the redirection above then sends each profile to its own home page.
      await client.invalidateQueries({ queryKey: keys.me });
    } catch (err) {
      setError(err);
    } finally {
      setPending(false);
    }
  }

  const fields = authFieldErrors(error);
  return (
    <AuthShell title="Se connecter">
      <form onSubmit={submit} className="flex flex-col gap-5" noValidate>
        <FormError message={generalError(error, fields)} />
        <Field label="Adresse e-mail" htmlFor="email" error={fields.email}>
          <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Mot de passe" htmlFor="password" error={fields.password}>
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        <Button type="submit" size="lg" loading={pending}>
          Se connecter
        </Button>
        <div className="flex flex-wrap justify-between gap-3 text-sm">
          <Link to="/mot-de-passe/oubli" className="inline-flex min-h-11 items-center text-rouge-fonce underline underline-offset-4">
            Mot de passe oublié ?
          </Link>
          <Link to="/inscription" className="inline-flex min-h-11 items-center text-rouge-fonce underline underline-offset-4">
            Créer un compte
          </Link>
        </div>
      </form>
    </AuthShell>
  );
}

export function SignupPage() {
  const me = useMe();
  const client = useQueryClient();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);
  const [verify, setVerify] = useState(false);

  if (me.data) return <Navigate to={homeOf(me.data.role)} replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      const result = await signup(email.trim(), password);
      if (result === "verify_email") {
        setVerify(true);
        return;
      }
      await client.invalidateQueries({ queryKey: keys.me });
      navigate("/bienvenue", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setPending(false);
    }
  }

  if (verify) {
    return (
      <AuthShell title="Vérifiez vos e-mails" intro={`Nous avons envoyé un lien de confirmation à ${email}.`}>
        <Link to="/connexion" className="inline-flex min-h-11 items-center text-rouge-fonce underline underline-offset-4">
          Revenir à la connexion
        </Link>
      </AuthShell>
    );
  }

  const fields = authFieldErrors(error);
  return (
    <AuthShell title="Créer un compte" intro="Compte étudiant, pour commander vos repas.">
      <form onSubmit={submit} className="flex flex-col gap-5" noValidate>
        <FormError message={generalError(error, fields)} />
        <Field label="Adresse e-mail" htmlFor="email" error={fields.email}>
          <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Mot de passe" htmlFor="password" hint="8 caractères minimum." error={fields.password}>
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        <Button type="submit" size="lg" loading={pending}>
          Créer mon compte
        </Button>
        <p className="text-sm text-encre-douce">
          Déjà inscrit ?{" "}
          <Link to="/connexion" className="inline-flex min-h-11 items-center text-rouge-fonce underline underline-offset-4">
            Se connecter
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await requestPasswordReset(email.trim());
      setSent(true);
    } catch (err) {
      setError(err);
    } finally {
      setPending(false);
    }
  }

  if (sent) {
    return (
      <AuthShell
        title="E-mail envoyé"
        intro={`Si un compte existe pour ${email}, vous allez recevoir un lien pour choisir un nouveau mot de passe.`}
      >
        <Link to="/connexion" className="inline-flex min-h-11 items-center text-rouge-fonce underline underline-offset-4">
          Revenir à la connexion
        </Link>
      </AuthShell>
    );
  }

  const fields = authFieldErrors(error);
  return (
    <AuthShell title="Mot de passe oublié">
      <form onSubmit={submit} className="flex flex-col gap-5" noValidate>
        <FormError message={generalError(error, fields)} />
        <Field label="Adresse e-mail" htmlFor="email" error={fields.email}>
          <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Button type="submit" size="lg" loading={pending}>
          Recevoir le lien
        </Button>
      </form>
    </AuthShell>
  );
}

export function ResetPasswordPage() {
  const { key = "" } = useParams();
  const client = useQueryClient();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await resetPassword(key, password);
      await client.invalidateQueries({ queryKey: keys.me });
      navigate("/connexion", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setPending(false);
    }
  }

  const fields = authFieldErrors(error);
  return (
    <AuthShell title="Nouveau mot de passe">
      <form onSubmit={submit} className="flex flex-col gap-5" noValidate>
        <FormError message={generalError(error, fields) ?? fields.key} />
        <Field label="Nouveau mot de passe" htmlFor="password" hint="8 caractères minimum." error={fields.password}>
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        <Button type="submit" size="lg" loading={pending}>
          Enregistrer le mot de passe
        </Button>
      </form>
    </AuthShell>
  );
}
