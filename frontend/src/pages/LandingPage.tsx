import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { useQuery } from '@tanstack/react-query';
import {
  Sparkles,
  UploadCloud,
  ScanFace,
  BrainCircuit,
  ShieldCheck,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Lock,
  Trash2,
  CheckCircle2,
  Scissors,
  Compass,
} from 'lucide-react';
import { hairstylesApi } from '@/services/api';
import { BeforeAfterSlider } from '@/components/comparison/BeforeAfterSlider';
import { FaceShapeIllustration } from '@/components/common/FaceShapeIllustrations';
import type { FaceShape, HairstyleKBItem } from '@/types';

const DEMO_TRANSFORMATIONS = [
  {
    name: 'Textured Crop',
    tag: 'Short • Low Taper • Low Maintenance',
    description:
      'Choppy textured layers on top with a clean natural low taper fade and subtle forward-resting fringe that frames angular and balanced features effortlessly.',
    afterUrl: '/assets/demo/hero-textured-crop.jpg',
  },
  {
    name: 'Modern Quiff',
    tag: 'Medium • Tapered Sides • Medium Maintenance',
    description:
      'Elevated, airy volume swept upward and slightly back at the front with natural strand definition—ideal for adding height and refined movement.',
    afterUrl: '/assets/demo/hero-modern-quiff.jpg',
  },
  {
    name: 'Professional Side Part',
    tag: 'Short–Medium • Executive Polish • Low Maintenance',
    description:
      'A crisp natural side part with clean tapered sides and smooth crown control, balancing boardroom refinement with effortless everyday wear.',
    afterUrl: '/assets/demo/hero-side-part.jpg',
  },
];

const HOW_IT_WORKS = [
  {
    step: '01',
    icon: UploadCloud,
    title: 'Upload Your Photo',
    desc: 'Upload a clear front-facing photograph of yourself with explicit privacy consent.',
  },
  {
    step: '02',
    icon: ScanFace,
    title: 'AI Face Analysis',
    desc: 'Our AI analyzes 478 facial landmarks, proportions, face shape, and visible hair characteristics.',
  },
  {
    step: '03',
    icon: BrainCircuit,
    title: 'Personalized Recommendations',
    desc: 'Discover hairstyles selected to complement your unique facial structure and maintenance goals.',
  },
  {
    step: '04',
    icon: Sparkles,
    title: 'Virtual Try-On',
    desc: 'See yourself wearing each recommended haircut directly on your original portrait with Generative AI.',
  },
];

const GALLERY_CATEGORIES = [
  'All Styles',
  'Trending',
  'Short',
  'Medium',
  'Long',
  'Curly',
  'Professional',
  'Classic',
  'Modern',
] as const;

const FACE_SHAPES: Array<{ shape: FaceShape; summary: string; styles: string[] }> = [
  {
    shape: 'Oval',
    summary: 'Harmoniously balanced proportions with a gently tapered jawline and soft forehead curve.',
    styles: ['Textured Crop', 'Modern Quiff', 'Lob Cut', 'Curtains'],
  },
  {
    shape: 'Round',
    summary: 'Closer length-to-width ratio with fuller cheekbones and softer, curved jawline contours.',
    styles: ['Modern Quiff', 'High Fade', 'Brush Up', 'Long Layers'],
  },
  {
    shape: 'Square',
    summary: 'Strong, sculpted jawline matching forehead and cheekbone width with defined jaw angles.',
    styles: ['French Crop', 'Side Part', 'Textured Bob', 'Low Taper Fade'],
  },
  {
    shape: 'Heart',
    summary: 'Broader forehead and temples tapering cleanly down toward a narrower, delicate chin.',
    styles: ['Curtains', 'Curtain Bangs', 'Textured Crop', 'Shag Cut'],
  },
  {
    shape: 'Diamond',
    summary: 'Prominent high cheekbones as the widest point with a slightly narrower forehead and jaw.',
    styles: ['Layered Cut', 'Wolf Cut', 'Pixie Cut', 'Slick Back'],
  },
  {
    shape: 'Oblong',
    summary: 'Elongated vertical length with balanced widths across the forehead, cheeks, and jaw.',
    styles: ['French Crop', 'Curly Fringe', 'Side-Swept Fringe', 'Bob Cut'],
  },
];

const FAQS = [
  {
    q: 'Does StyleMorph AI keep my actual face or generate a random model?',
    a: 'Every virtual try-on request uses your unchanged, orientation-normalized original uploaded photograph as the primary identity reference. Only the hairstyle and immediately surrounding hair region are edited.',
  },
  {
    q: 'How should I interpret my estimated face shape?',
    a: 'Face shape classification is a practical 2D styling guideline based on normalized MediaPipe facial proportions—never a strict rule. You can manually adjust your face shape or hair attributes anytime before generating.',
  },
  {
    q: 'Are my uploaded photographs private and removable?',
    a: 'Yes. Portraits are never placed in public folders and are delivered solely to you via authorized or short-lived signed URLs. You can permanently erase single images, full sessions, or your entire account in one click.',
  },
  {
    q: 'Can I describe a custom haircut or upload a style inspiration image?',
    a: 'Yes. Open the Custom Virtual Try-On Studio to write your own hairstyle prompt, select length, texture, colour, and fade, and optionally upload a hairstyle inspiration reference (used strictly for hair shape guidance—never copying another person’s face).',
  },
];

function resolveCardImage(style: HairstyleKBItem): string | null {
  if (style.reference_image_url) return style.reference_image_url;
  const n = style.name.toLowerCase();
  if (n.includes('textured crop')) return '/assets/demo/hero-textured-crop.jpg';
  if (n.includes('quiff')) return '/assets/demo/hero-modern-quiff.jpg';
  if (n.includes('side part')) return '/assets/demo/hero-side-part.jpg';
  if (n.includes('curtain') || n.includes('bro flow')) return '/assets/demo/hero-original.jpg';
  return null;
}

export function LandingPage() {
  const [showcaseIdx, setShowcaseIdx] = useState(0);
  const [activeCategory, setActiveCategory] = useState<(typeof GALLERY_CATEGORIES)[number]>('All Styles');
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const { data: galleryData } = useQuery({
    queryKey: ['landing-hairstyles-all'],
    queryFn: () => hairstylesApi.list({ limit: '60' }),
    staleTime: 5 * 60 * 1000,
  });

  const filteredGallery = useMemo(() => {
    const items = galleryData?.items || [];
    const featuredOrder = ['HS001', 'HS003', 'HS012', 'HS002', 'HS010', 'HS019', 'HS005', 'HS018'];
    let filtered = items;
    if (activeCategory === 'Trending') {
      filtered = items.filter((h) => h.category === 'Trendy' || h.category === 'Modern');
    } else if (activeCategory === 'Short' || activeCategory === 'Medium' || activeCategory === 'Long') {
      filtered = items.filter((h) => h.hair_length === activeCategory);
    } else if (activeCategory === 'Curly') {
      filtered = items.filter((h) => h.suitable_hair_types.includes('Curly'));
    } else if (activeCategory !== 'All Styles') {
      filtered = items.filter((h) => h.category === activeCategory);
    }
    const sorted = [...filtered].sort((a, b) => {
      const ia = featuredOrder.indexOf(a.id);
      const ib = featuredOrder.indexOf(b.id);
      if (ia !== -1 && ib !== -1) return ia - ib;
      if (ia !== -1) return -1;
      if (ib !== -1) return 1;
      return (resolveCardImage(b) ? 1 : 0) - (resolveCardImage(a) ? 1 : 0);
    });
    return sorted.slice(0, 8);
  }, [galleryData, activeCategory]);

  const currentDemo = DEMO_TRANSFORMATIONS[showcaseIdx];

  return (
    <div className="overflow-x-hidden">
      {/* =====================================================================
          SECTION 4 — CINEMATIC HERO
      ===================================================================== */}
      <section className="relative pb-24 pt-12 sm:pt-20 lg:pt-24">
        <div className="ambient-violet pointer-events-none absolute inset-0 -z-10" />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid items-center gap-14 lg:grid-cols-12">
            {/* Left Editorial Column */}
            <motion.div
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="lg:col-span-6"
            >
              <span className="inline-flex items-center gap-2 rounded-full border border-[#A78BFA]/35 bg-[#A78BFA]/10 px-4 py-1.5 text-[11px] font-bold uppercase tracking-[0.18em] text-[#C4B5FD]">
                <Sparkles className="h-3.5 w-3.5 text-[#A78BFA]" />
                AI-POWERED PERSONAL STYLING
              </span>

              <h1 className="mt-6 font-display text-4xl font-extrabold leading-[1.06] tracking-tight text-foreground sm:text-5xl lg:text-[64px]">
                Discover Your
                <br />
                <span className="accent-gradient-text">Perfect Haircut</span>
                <br />
                with AI.
              </h1>

              <p className="mt-6 max-w-xl text-base leading-relaxed text-muted sm:text-lg">
                Upload your photo, discover hairstyles that complement your facial features, and see
                yourself wearing them before stepping into the salon.
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-4">
                <Link
                  to="/studio"
                  className="accent-button inline-flex items-center gap-2 rounded-2xl px-7 py-4 text-sm sm:text-base"
                >
                  Try Your New Look
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/explore"
                  className="inline-flex items-center gap-2 rounded-2xl border border-border bg-card/90 px-6 py-4 text-sm font-semibold text-foreground hover:border-[#A78BFA]/60 transition-colors sm:text-base"
                >
                  <Compass className="h-4 w-4 text-[#A78BFA]" />
                  Explore Hairstyles
                </Link>
              </div>

              {/* Three Feature Indicators */}
              <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-3 border-t border-border/70 pt-6 text-xs font-medium text-muted">
                <span className="inline-flex items-center gap-2">
                  <ScanFace className="h-4 w-4 text-[#A78BFA]" />
                  Personalized AI Analysis
                </span>
                <span className="inline-flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-[#6366F1]" />
                  Realistic Virtual Try-On
                </span>
                <span className="inline-flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-[#22C55E]" />
                  Privacy First
                </span>
              </div>
            </motion.div>

            {/* Right Column — Overlapping Same-Person 3-Portrait Studio Composition */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.1 }}
              className="relative lg:col-span-6"
            >
              <div className="relative mx-auto flex min-h-[430px] max-w-[560px] items-center justify-center sm:min-h-[490px]">
                {/* Ambient halo behind center portrait */}
                <div className="pointer-events-none absolute h-72 w-72 rounded-full bg-gradient-to-tr from-[#A78BFA]/25 to-[#6366F1]/20 blur-3xl" />

                {/* Left Card — Textured Crop (same person) */}
                <motion.div
                  animate={{ y: [0, -6, 0] }}
                  transition={{ duration: 5.5, repeat: Infinity, ease: 'easeInOut' }}
                  className="absolute left-0 top-12 z-10 w-[40%] -rotate-6 overflow-hidden rounded-3xl border border-[#A78BFA]/40 bg-card shadow-card sm:left-2"
                >
                  <div className="relative aspect-[3/4]">
                    <img
                      src="/assets/demo/hero-textured-crop.jpg"
                      alt="Example transformation: Textured Crop on same person"
                      className="h-full w-full object-cover"
                    />
                    <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/40 to-transparent p-3">
                      <span className="inline-block rounded-full bg-[#A78BFA]/90 px-2 py-0.5 text-[10px] font-bold text-[#09090B]">
                        Try-On 01
                      </span>
                      <p className="mt-1 text-xs font-semibold text-white">Textured Crop</p>
                    </div>
                  </div>
                </motion.div>

                {/* Right Card — Modern Quiff (same person) */}
                <motion.div
                  animate={{ y: [0, 6, 0] }}
                  transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
                  className="absolute right-0 top-12 z-10 w-[40%] rotate-6 overflow-hidden rounded-3xl border border-[#6366F1]/45 bg-card shadow-card sm:right-2"
                >
                  <div className="relative aspect-[3/4]">
                    <img
                      src="/assets/demo/hero-modern-quiff.jpg"
                      alt="Example transformation: Modern Quiff on same person"
                      className="h-full w-full object-cover"
                    />
                    <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/40 to-transparent p-3">
                      <span className="inline-block rounded-full bg-[#6366F1] px-2 py-0.5 text-[10px] font-bold text-white">
                        Try-On 02
                      </span>
                      <p className="mt-1 text-xs font-semibold text-white">Modern Quiff</p>
                    </div>
                  </div>
                </motion.div>

                {/* Centre Foreground Card — Original Portrait */}
                <div className="relative z-20 w-[49%] overflow-hidden rounded-3xl border-2 border-white/20 bg-card shadow-[0_24px_70px_rgba(0,0,0,0.65)]">
                  <div className="relative aspect-[3/4]">
                    <img
                      src="/assets/demo/hero-original.jpg"
                      alt="Example original studio portrait"
                      className="h-full w-full object-cover"
                    />
                    <span className="absolute left-3 top-3 rounded-full bg-black/75 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-white backdrop-blur-md">
                      Original Photo
                    </span>
                    <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/30 to-transparent p-3.5 text-center">
                      <p className="text-xs font-semibold text-white">Identity Preserved</p>
                      <p className="text-[10px] text-zinc-300">Example Demonstration</p>
                    </div>
                  </div>
                </div>

                {/* Floating Glass UI Badges */}
                <div className="glass-panel absolute -top-2 left-4 z-30 flex items-center gap-2 rounded-full px-3.5 py-1.5 text-[11px] font-semibold text-foreground shadow-card sm:left-10">
                  <span className="h-2 w-2 rounded-full bg-[#A78BFA]" />
                  Face Shape: Oval
                </div>
                <div className="glass-panel absolute -top-1 right-2 z-30 flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[11px] font-semibold text-[#22C55E] shadow-card sm:right-6">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  AI Analysis Complete
                </div>
                <div className="glass-panel absolute -bottom-2 left-2 z-30 hidden items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[11px] font-medium text-[#C4B5FD] shadow-card sm:flex">
                  <BrainCircuit className="h-3.5 w-3.5" />
                  Personalized Recommendations
                </div>
                <div className="glass-panel absolute -bottom-2 right-2 z-30 flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[11px] font-semibold text-foreground shadow-card sm:right-6">
                  <Sparkles className="h-3.5 w-3.5 text-[#A78BFA]" />
                  Virtual Try-On Ready
                </div>
              </div>
              <p className="mt-6 text-center text-[11px] text-muted">
                * Example demonstration portraits of the same subject showing independent hairstyle edits.
              </p>
            </motion.div>
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION 5 — HOW IT WORKS (4 Horizontally Connected Cards)
      ===================================================================== */}
      <section id="how-it-works" className="border-y border-border/60 bg-surface py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
              Seamless Process
            </span>
            <h2 className="mt-3 font-display text-3xl font-bold text-foreground sm:text-4xl">
              Your New Look in Four Simple Steps
            </h2>
          </div>

          <div className="relative mt-14">
            {/* Animated Connecting Gradient Line (Desktop) */}
            <div className="pointer-events-none absolute left-[12%] right-[12%] top-12 hidden h-px bg-gradient-to-r from-transparent via-[#A78BFA]/50 to-transparent lg:block" />

            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {HOW_IT_WORKS.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <motion.div
                    key={item.step}
                    initial={{ opacity: 0, y: 18 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, amount: 0.2 }}
                    transition={{ duration: 0.4, delay: idx * 0.08 }}
                    className="group relative rounded-3xl border border-border bg-card p-6 transition-all hover:-translate-y-1 hover:border-[#A78BFA]/55 hover:shadow-glow"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-[#A78BFA]/20 to-[#6366F1]/20 text-[#C4B5FD] ring-1 ring-[#A78BFA]/30 transition-transform group-hover:scale-105">
                        <Icon className="h-5 w-5" />
                      </div>
                      <span className="font-display text-sm font-bold tracking-widest text-[#A78BFA]/70">
                        STEP {item.step}
                      </span>
                    </div>
                    <h3 className="mt-6 text-lg font-bold text-foreground">{item.title}</h3>
                    <p className="mt-2.5 text-sm leading-relaxed text-muted">{item.desc}</p>
                  </motion.div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION 6 — INTERACTIVE BEFORE-AND-AFTER SHOWCASE
      ===================================================================== */}
      <section className="py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
                Interactive Demonstration
              </span>
              <h2 className="mt-3 font-display text-3xl font-bold text-foreground sm:text-4xl">
                Same You.
                <br />
                <span className="accent-gradient-text">A Whole New Look.</span>
              </h2>
              <p className="mt-4 text-sm leading-relaxed text-muted sm:text-base">
                Drag the divider across the portrait to inspect how our virtual try-on keeps facial
                structure, lighting, skin texture, clothing, and background intact while transforming only the haircut.
              </p>

              {/* Current Hairstyle Details Card */}
              <div className="mt-7 rounded-3xl border border-border bg-card p-6">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-full bg-[#A78BFA]/15 px-3 py-1 text-[11px] font-semibold text-[#C4B5FD]">
                    Example {showcaseIdx + 1} of {DEMO_TRANSFORMATIONS.length}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      aria-label="Previous demonstration hairstyle"
                      onClick={() =>
                        setShowcaseIdx((i) => (i - 1 + DEMO_TRANSFORMATIONS.length) % DEMO_TRANSFORMATIONS.length)
                      }
                      className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-elevated text-foreground hover:border-[#A78BFA]"
                    >
                      <ChevronLeft className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      aria-label="Next demonstration hairstyle"
                      onClick={() => setShowcaseIdx((i) => (i + 1) % DEMO_TRANSFORMATIONS.length)}
                      className="flex h-9 w-9 items-center justify-center rounded-xl border border-border bg-elevated text-foreground hover:border-[#A78BFA]"
                    >
                      <ChevronRight className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <h3 className="mt-4 font-display text-2xl font-bold text-foreground">{currentDemo.name}</h3>
                <p className="mt-1 text-xs font-medium text-[#A78BFA]">{currentDemo.tag}</p>
                <p className="mt-3 text-sm leading-relaxed text-muted">{currentDemo.description}</p>

                <div className="mt-5 flex flex-wrap gap-2">
                  {DEMO_TRANSFORMATIONS.map((d, idx) => (
                    <button
                      key={d.name}
                      type="button"
                      onClick={() => setShowcaseIdx(idx)}
                      className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold transition-all ${
                        showcaseIdx === idx
                          ? 'bg-gradient-to-r from-[#A78BFA] to-[#6366F1] text-white'
                          : 'border border-border bg-elevated text-muted hover:text-foreground'
                      }`}
                    >
                      {d.name}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="lg:col-span-7">
              <BeforeAfterSlider
                originalUrl="/assets/demo/hero-original.jpg"
                generatedUrl={currentDemo.afterUrl}
                hairstyleName={currentDemo.name}
              />
            </div>
          </div>
        </div>
      </section>

      {/* =====================================================================
          SECTION 7 — EXPLORE HAIRSTYLES GALLERY
      ===================================================================== */}
      <section className="border-y border-border/60 bg-surface py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
                Curated Style Library
              </span>
              <h2 className="mt-2 font-display text-3xl font-bold text-foreground sm:text-4xl">
                Find a Style That Feels Like You
              </h2>
            </div>
            <Link
              to="/explore"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#C4B5FD] hover:underline"
            >
              Browse All 55+ Hairstyles <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {/* Animated Category Filter Pills */}
          <div className="mt-7 flex flex-wrap gap-2">
            {GALLERY_CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setActiveCategory(cat)}
                className={`rounded-full px-4 py-2 text-xs font-semibold transition-all ${
                  activeCategory === cat
                    ? 'bg-gradient-to-r from-[#A78BFA] to-[#6366F1] text-white shadow-glow'
                    : 'border border-border bg-card text-muted hover:border-[#A78BFA]/50 hover:text-foreground'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={activeCategory}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.25 }}
              className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4"
            >
              {filteredGallery.map((style) => {
                const imgUrl = resolveCardImage(style);
                return (
                  <article
                    key={style.id}
                    className="group flex flex-col overflow-hidden rounded-3xl border border-border bg-card transition-all hover:border-[#A78BFA]/55 hover:shadow-card"
                  >
                    <div className="relative aspect-[4/5] overflow-hidden bg-gradient-to-br from-[#22222C] via-[#18181F] to-[#101014]">
                      {imgUrl ? (
                        <img
                          src={imgUrl}
                          alt={style.name}
                          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                        />
                      ) : (
                        <div className="flex h-full flex-col items-center justify-center p-6 text-center">
                          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#A78BFA]/15 text-[#C4B5FD]">
                            <Scissors className="h-6 w-6" />
                          </div>
                          <span className="mt-3 font-display text-sm font-bold text-foreground">{style.name}</span>
                          <span className="mt-1 text-xs text-muted">{style.category} • {style.hair_length}</span>
                        </div>
                      )}
                      <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/25 to-transparent p-4">
                        <span className="rounded-full bg-black/70 px-2.5 py-0.5 text-[10px] font-semibold text-[#C4B5FD] backdrop-blur-md">
                          {style.hair_length} • {style.maintenance} Maint.
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-1 flex-col justify-between p-5">
                      <div>
                        <h3 className="font-display text-base font-bold text-foreground">{style.name}</h3>
                        <div className="mt-2.5 flex flex-wrap gap-1">
                          {style.suitable_face_shapes.slice(0, 3).map((fs) => (
                            <span key={fs} className="rounded-md bg-elevated px-2 py-0.5 text-[10px] font-medium text-muted">
                              {fs}
                            </span>
                          ))}
                        </div>
                      </div>
                      <Link
                        to={`/studio?hairstyleId=${style.id}`}
                        className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-xl border border-border bg-elevated py-2.5 text-xs font-semibold text-foreground hover:border-[#A78BFA] hover:text-[#C4B5FD] transition-colors"
                      >
                        <Sparkles className="h-3.5 w-3.5 text-[#A78BFA]" /> Try This Style
                      </Link>
                    </div>
                  </article>
                );
              })}
            </motion.div>
          </AnimatePresence>
        </div>
      </section>

      {/* =====================================================================
          SECTION 8 — AI FACE SHAPE GUIDE (6 Illustrated Cards)
      ===================================================================== */}
      <section id="face-shape-guide" className="py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-[0.18em] text-[#A78BFA]">
              Facial Geometry Education
            </span>
            <h2 className="mt-3 font-display text-3xl font-bold text-foreground sm:text-4xl">
              Understand Your Face Shape
            </h2>
            <p className="mt-3 text-sm text-muted">
              Face shape recommendations are flexible styling guidelines designed to balance proportion and volume—never rigid rules.
            </p>
          </div>

          <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FACE_SHAPES.map((item) => (
              <div
                key={item.shape}
                className="flex flex-col justify-between rounded-3xl border border-border bg-card p-6 transition-all hover:border-[#A78BFA]/50"
              >
                <div className="flex items-start gap-4">
                  <div className="shrink-0 rounded-2xl border border-border bg-surface p-2.5">
                    <FaceShapeIllustration shape={item.shape} className="h-16 w-16" />
                  </div>
                  <div>
                    <h3 className="font-display text-lg font-bold text-foreground">{item.shape}</h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-muted">{item.summary}</p>
                  </div>
                </div>
                <div className="mt-5 border-t border-border/60 pt-4">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#A78BFA]">
                    Example Suitable Styles
                  </span>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {item.styles.map((s) => (
                      <span key={s} className="rounded-lg bg-elevated px-2.5 py-1 text-[11px] font-medium text-foreground">
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* =====================================================================
          ABOUT / PRIVACY & FAQ
      ===================================================================== */}
      <section id="about" className="border-t border-border/60 bg-surface py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-12 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <div className="rounded-3xl border border-border bg-card p-8">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#22C55E]/15 text-[#22C55E]">
                  <ShieldCheck className="h-6 w-6" />
                </div>
                <h2 className="mt-5 font-display text-2xl font-bold text-foreground">
                  Privacy-First AI Architecture
                </h2>
                <p className="mt-2.5 text-sm leading-relaxed text-muted">
                  Your photographs remain yours. StyleMorph AI enforces private authenticated storage,
                  server-side API secrets, and immediate user-initiated deletion.
                </p>
                <ul className="mt-6 space-y-3.5 text-sm text-muted">
                  <li className="flex items-start gap-2.5">
                    <Lock className="mt-0.5 h-4 w-4 shrink-0 text-[#A78BFA]" />
                    Signed, short-lived image URLs—never public directories.
                  </li>
                  <li className="flex items-start gap-2.5">
                    <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#22C55E]" />
                    Zero AI provider keys exposed to the browser.
                  </li>
                  <li className="flex items-start gap-2.5">
                    <Trash2 className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
                    Delete individual results, sessions, or your account anytime.
                  </li>
                </ul>
              </div>
            </div>

            <div id="faq" className="lg:col-span-7">
              <h2 className="font-display text-2xl font-bold text-foreground">Frequently Asked Questions</h2>
              <div className="mt-5 space-y-3">
                {FAQS.map((item, idx) => {
                  const isOpen = openFaq === idx;
                  return (
                    <div key={item.q} className="rounded-2xl border border-border bg-card">
                      <button
                        type="button"
                        onClick={() => setOpenFaq(isOpen ? null : idx)}
                        aria-expanded={isOpen}
                        className="flex w-full items-center justify-between gap-4 px-6 py-4 text-left text-sm font-semibold text-foreground"
                      >
                        {item.q}
                        <ChevronDown
                          className={`h-4 w-4 shrink-0 text-muted transition-transform ${
                            isOpen ? 'rotate-180 text-[#A78BFA]' : ''
                          }`}
                        />
                      </button>
                      {isOpen && (
                        <div className="border-t border-border/60 px-6 py-4 text-sm leading-relaxed text-muted">
                          {item.a}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Final Call-to-Action */}
          <div className="mt-20 overflow-hidden rounded-3xl border border-[#A78BFA]/35 bg-gradient-to-br from-[#18181F] via-[#1C1830] to-[#101014] p-10 text-center shadow-glow-indigo sm:p-16">
            <h2 className="font-display text-3xl font-bold text-white sm:text-4xl">
              Your Hair. Your Style. <span className="accent-gradient-text">Reimagined by AI.</span>
            </h2>
            <p className="mx-auto mt-3 max-w-xl text-sm text-zinc-300 sm:text-base">
              Upload one portrait, review your personalized recommendations and barber instructions,
              and compare photorealistic virtual try-on previews side by side.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3.5">
              <Link to="/studio" className="accent-button inline-flex items-center gap-2 rounded-2xl px-8 py-4 text-sm">
                Start Free Haircut Analysis <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/custom-tryon"
                className="inline-flex items-center gap-2 rounded-2xl border border-white/15 bg-white/5 px-6 py-4 text-sm font-semibold text-white hover:bg-white/10 transition-colors"
              >
                Open Custom Try-On Studio
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
