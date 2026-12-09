import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Loader2, Eye, EyeOff, ArrowLeft, ShieldCheck, Sparkles } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { extractErrorMessage } from '@/services/api';
import { BrandLogo } from '@/components/common/BrandLogo';

const loginSchema = z.object({
  email: z.string().email('Please enter a valid email address.'),
  password: z.string().min(1, 'Password is required.'),
  rememberMe: z.boolean().optional(),
});

const registerSchema = z
  .object({
    name: z.string().min(2, 'Name must be at least 2 characters.'),
    email: z.string().email('Please enter a valid email address.'),
    password: z.string().min(8, 'Password must be at least 8 characters.'),
    confirmPassword: z.string(),
  })
  .refine((d) => d.password === d.confirmPassword, {
    message: 'Passwords do not match.',
    path: ['confirmPassword'],
  });

type LoginValues = z.infer<typeof loginSchema>;
type RegisterValues = z.infer<typeof registerSchema>;

function AuthSplitShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-12">
      {/* Left Cinematic Visual Panel */}
      <div className="relative hidden overflow-hidden border-r border-border bg-[#09090B] lg:col-span-6 lg:flex lg:flex-col lg:justify-between lg:p-12">
        <img
          src="/assets/demo/auth-editorial.jpg"
          alt="StyleMorph AI luxury hairstyling showcase"
          className="absolute inset-0 h-full w-full object-cover opacity-55"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#09090B] via-[#09090B]/55 to-[#09090B]/30" />

        <div className="relative z-10">
          <Link to="/">
            <BrandLogo size="md" showTagline />
          </Link>
        </div>

        <div className="relative z-10 max-w-lg space-y-5">
          <span className="inline-flex items-center gap-2 rounded-full border border-[#A78BFA]/40 bg-[#09090B]/70 px-3.5 py-1 text-xs font-semibold text-[#C4B5FD] backdrop-blur-md">
            <Sparkles className="h-3.5 w-3.5" /> Identity-Preserving Virtual Try-On
          </span>
          <h2 className="font-display text-4xl font-extrabold leading-tight text-white">
            Step into the salon already knowing{' '}
            <span className="accent-gradient-text">it suits you.</span>
          </h2>
          <p className="text-sm leading-relaxed text-zinc-300">
            Analyze 478 facial landmarks, receive tailored haircut recommendations with professional barber
            instructions, and preview every style directly on your own portrait.
          </p>
          <div className="flex items-center gap-2 text-xs text-zinc-400">
            <ShieldCheck className="h-4 w-4 text-[#22C55E]" />
            Private signed photo storage • Permanent deletion anytime
          </div>
        </div>
      </div>

      {/* Right Form Panel */}
      <div className="flex flex-col justify-between px-6 py-8 sm:px-12 lg:col-span-6 lg:px-16">
        <div className="flex items-center justify-between">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-foreground transition-colors"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Home
          </Link>
          <div className="lg:hidden">
            <BrandLogo size="sm" />
          </div>
        </div>

        <div className="mx-auto my-10 w-full max-w-md">
          <h1 className="font-display text-3xl font-extrabold text-foreground">{title}</h1>
          <p className="mt-2 text-sm text-muted">{subtitle}</p>
          <div className="mt-7">{children}</div>
        </div>

        <p className="text-center text-xs text-muted">
          © {new Date().getFullYear()} StyleMorph AI • Privacy-First Styling Platform
        </p>
      </div>
    </div>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [forgotInfo, setForgotInfo] = useState(false);

  const from = (location.state as { from?: string } | null)?.from || '/dashboard';

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { rememberMe: true },
  });

  const onSubmit = async (values: LoginValues) => {
    setServerError(null);
    try {
      await login(values.email, values.password);
      notify('success', 'Welcome back to StyleMorph AI');
      navigate(from, { replace: true });
    } catch (err) {
      setServerError(extractErrorMessage(err, 'Invalid email or password.'));
    }
  };

  return (
    <AuthSplitShell
      title="Sign In"
      subtitle="Access your private AI studio, saved hairstyles, and virtual try-on history."
    >
      {serverError && (
        <div role="alert" className="mb-5 flex items-start gap-2 rounded-2xl border border-danger/40 bg-danger/10 p-3.5 text-xs text-danger">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{serverError}</span>
        </div>
      )}

      {forgotInfo && (
        <div className="mb-5 rounded-2xl border border-[#A78BFA]/35 bg-[#A78BFA]/10 p-3.5 text-xs text-[#C4B5FD]">
          Password reset emails require an SMTP provider configured on the backend. Contact your deployment administrator or create a fresh account in local dev mode.
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        <div>
          <label htmlFor="login-email" className="block text-xs font-semibold text-muted">
            Email Address
          </label>
          <input
            id="login-email"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            {...register('email')}
            className="mt-1.5 w-full rounded-xl border border-border bg-card px-4 py-3 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
          />
          {errors.email && <p className="mt-1 text-xs text-danger">{errors.email.message}</p>}
        </div>

        <div>
          <label htmlFor="login-password" className="block text-xs font-semibold text-muted">
            Password
          </label>
          <div className="relative mt-1.5">
            <input
              id="login-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              placeholder="Enter your password"
              {...register('password')}
              className="w-full rounded-xl border border-border bg-card py-3 pl-4 pr-11 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
            />
            <button
              type="button"
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword((v) => !v)}
              className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1 text-muted hover:text-foreground"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          {errors.password && <p className="mt-1 text-xs text-danger">{errors.password.message}</p>}
        </div>

        <div className="flex items-center justify-between text-xs">
          <label className="flex cursor-pointer items-center gap-2 text-muted">
            <input type="checkbox" {...register('rememberMe')} className="h-4 w-4 rounded accent-[#A78BFA]" />
            Remember me
          </label>
          <button
            type="button"
            onClick={() => setForgotInfo((v) => !v)}
            className="font-semibold text-[#A78BFA] hover:underline"
          >
            Forgot password?
          </button>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="accent-button flex w-full items-center justify-center gap-2 rounded-2xl py-3.5 text-sm"
        >
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
          Sign In
        </button>
      </form>

      <p className="mt-6 text-center text-xs text-muted">
        Don't have an account yet?{' '}
        <Link to="/register" className="font-semibold text-[#C4B5FD] hover:underline">
          Create Account
        </Link>
      </p>
    </AuthSplitShell>
  );
}

export function RegisterPage() {
  const { register: registerUser } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });

  const onSubmit = async (values: RegisterValues) => {
    setServerError(null);
    try {
      await registerUser(values.name, values.email, values.password);
      notify('success', 'Account Created', 'Welcome to StyleMorph AI!');
      navigate('/studio', { replace: true });
    } catch (err) {
      setServerError(extractErrorMessage(err, 'Registration failed. Please try again.'));
    }
  };

  return (
    <AuthSplitShell
      title="Create Account"
      subtitle="Start your personalized AI haircut analysis and virtual try-on workspace."
    >
      {serverError && (
        <div role="alert" className="mb-5 flex items-start gap-2 rounded-2xl border border-danger/40 bg-danger/10 p-3.5 text-xs text-danger">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{serverError}</span>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        <div>
          <label htmlFor="reg-name" className="block text-xs font-semibold text-muted">Full Name</label>
          <input
            id="reg-name"
            type="text"
            autoComplete="name"
            placeholder="Alex Rivera"
            {...register('name')}
            className="mt-1.5 w-full rounded-xl border border-border bg-card px-4 py-3 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
          />
          {errors.name && <p className="mt-1 text-xs text-danger">{errors.name.message}</p>}
        </div>

        <div>
          <label htmlFor="reg-email" className="block text-xs font-semibold text-muted">Email Address</label>
          <input
            id="reg-email"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            {...register('email')}
            className="mt-1.5 w-full rounded-xl border border-border bg-card px-4 py-3 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
          />
          {errors.email && <p className="mt-1 text-xs text-danger">{errors.email.message}</p>}
        </div>

        <div>
          <label htmlFor="reg-password" className="block text-xs font-semibold text-muted">Password (min 8 chars)</label>
          <div className="relative mt-1.5">
            <input
              id="reg-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Create a strong password"
              {...register('password')}
              className="w-full rounded-xl border border-border bg-card py-3 pl-4 pr-11 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
            />
            <button
              type="button"
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword((v) => !v)}
              className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1 text-muted hover:text-foreground"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          {errors.password && <p className="mt-1 text-xs text-danger">{errors.password.message}</p>}
        </div>

        <div>
          <label htmlFor="reg-confirm" className="block text-xs font-semibold text-muted">Confirm Password</label>
          <input
            id="reg-confirm"
            type={showPassword ? 'text' : 'password'}
            autoComplete="new-password"
            placeholder="Repeat your password"
            {...register('confirmPassword')}
            className="mt-1.5 w-full rounded-xl border border-border bg-card px-4 py-3 text-sm text-foreground focus:border-[#A78BFA] focus:outline-none"
          />
          {errors.confirmPassword && <p className="mt-1 text-xs text-danger">{errors.confirmPassword.message}</p>}
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="accent-button flex w-full items-center justify-center gap-2 rounded-2xl py-3.5 text-sm"
        >
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
          Create Account
        </button>
      </form>

      <p className="mt-6 text-center text-xs text-muted">
        Already have an account?{' '}
        <Link to="/login" className="font-semibold text-[#C4B5FD] hover:underline">
          Sign In
        </Link>
      </p>
    </AuthSplitShell>
  );
}
