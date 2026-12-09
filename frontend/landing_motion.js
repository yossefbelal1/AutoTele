const { useState, useEffect, useRef } = React;

/* -------------------------------------------------------------------------- */
/* Monochrome Apple-Minimalist Vector Symbols (Ultra-Light 1.5px Stroke)      */
/* -------------------------------------------------------------------------- */
const Icon = ({ children, className = 'w-5 h-5' }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.5"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
    aria-hidden="true"
  >
    {children}
  </svg>
);

const Icons = {
  ArrowRight: ({ className = 'w-4 h-4' }) => (
    <Icon className={className}>
      <path d="M5 12h14" />
      <path d="m12 5 7 7-7 7" />
    </Icon>
  ),
  ArrowLeft: ({ className = 'w-4 h-4' }) => (
    <Icon className={className}>
      <path d="M19 12H5" />
      <path d="m12 19-7-7 7-7" />
    </Icon>
  ),
  Check: ({ className = 'w-4 h-4' }) => (
    <Icon className={className}>
      <path d="M20 6 9 17l-5-5" />
    </Icon>
  ),
  Plus: ({ className = 'w-4 h-4' }) => (
    <Icon className={className}>
      <path d="M12 5v14" />
      <path d="M5 12h14" />
    </Icon>
  ),
  Globe: ({ className = 'w-4 h-4' }) => (
    <Icon className={className}>
      <circle cx="12" cy="12" r="10" />
      <path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20" />
      <path d="M2 12h20" />
    </Icon>
  ),
  Play: ({ className = 'w-4 h-4' }) => (
    <Icon className={className}>
      <polygon points="6 4 20 12 6 20 6 4" fill="currentColor" stroke="none" />
    </Icon>
  ),
  Layers: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <path d="m12 2 10 5.5-10 5.5L2 7.5 12 2Z" />
      <path d="m2 12.5 10 5.5 10-5.5" />
      <path d="m2 17.5 10 5.5 10-5.5" />
    </Icon>
  ),
  Trash: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <path d="M3 6h18" />
      <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
    </Icon>
  ),
  Shield: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
      <path d="m9 12 2 2 4-4" />
    </Icon>
  ),
  Terminal: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <polyline points="4 17 10 11 4 5" />
      <line x1="12" y1="19" x2="20" y2="19" />
    </Icon>
  ),
  FolderSync: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z" />
      <path d="m9 13 3-3 3 3" />
    </Icon>
  ),
  Clock: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <circle cx="12" cy="12" r="10" />
      <polyline points="12 6 12 12 16 14" />
    </Icon>
  ),
  Sparkle: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <path d="M12 3v18" />
      <path d="M3 12h18" />
      <path d="m5.6 5.6 12.8 12.8" />
      <path d="m18.4 5.6-12.8 12.8" />
    </Icon>
  ),
  Close: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <path d="M18 6 6 18" />
      <path d="m6 6 12 12" />
    </Icon>
  ),
  Menu: ({ className = 'w-5 h-5' }) => (
    <Icon className={className}>
      <line x1="4" y1="7" x2="20" y2="7" />
      <line x1="4" y1="12" x2="20" y2="12" />
      <line x1="4" y1="17" x2="20" y2="17" />
    </Icon>
  ),
};

/* -------------------------------------------------------------------------- */
/* Apple-Grade 3D Interactive TiltCard ("Cards that tilt toward you")       */
/* -------------------------------------------------------------------------- */
const TiltCard = ({
  children,
  className = '',
  maxTiltX = 8,
  maxTiltY = 9,
  onClick,
  as = 'div',
  ...rest
}) => {
  const cardRef = useRef(null);

  const handlePointerMove = (e) => {
    const el = cardRef.current;
    if (!el || window.matchMedia('(pointer: coarse)').matches) return;
    const rect = el.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;

    const rotY = (px - 0.5) * (maxTiltY * 2);
    const rotX = (0.5 - py) * (maxTiltX * 2);

    el.style.transform = `perspective(1050px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) scale3d(1.014, 1.014, 1.014)`;
    el.style.setProperty('--gx', `${(px * 100).toFixed(1)}%`);
    el.style.setProperty('--gy', `${(py * 100).toFixed(1)}%`);
    el.style.setProperty('--mx', `${(e.clientX - rect.left).toFixed(0)}px`);
    el.style.setProperty('--my', `${(e.clientY - rect.top).toFixed(0)}px`);
  };

  const handlePointerLeave = () => {
    const el = cardRef.current;
    if (!el) return;
    el.style.transform = 'perspective(1050px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)';
  };

  const Tag = as;

  return (
    <Tag
      ref={cardRef}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      onClick={onClick}
      className={`tilt-card ${className}`}
      {...rest}
    >
      <div className="tilt-glare" />
      {children}
    </Tag>
  );
};

/* -------------------------------------------------------------------------- */
/* Bespoke Apple Studio Assets Map                                            */
/* -------------------------------------------------------------------------- */
const ASSETS = {
  heroEmblem: 'assets/hero-emblem-apple.jpg',
  wave: 'assets/card-wave-engine.jpg',
  ttl: 'assets/card-ttl-cleaner.jpg',
  vault: 'assets/card-socks-vault.jpg',
  cloud: 'assets/card-cloud-sync.jpg',
};

/* -------------------------------------------------------------------------- */
/* Bilingual Copy Dictionary (Arabic RTL + English LTR)                       */
/* -------------------------------------------------------------------------- */
const COPY = {
  ar: {
    pageTitle: 'AutoTele | البنية السحابية الذكية لأتمتة قنوات تليجرام',
    nav: {
      about: 'عن المنصة',
      oldWay: 'المشكلة',
      stack: 'البنية',
      workflows: 'الأوامر',
      pricing: 'الباقات',
      faq: 'الأسئلة',
      login: 'تسجيل الدخول',
      cta: 'ابدأ مجاناً',
    },
    hero: {
      eyebrow: 'AUTOTELE CLOUD ENGINE',
      headlineLine1: 'حوّل قنوات تليجرام المعقدة إلى',
      headlineLine2: 'عمليات نشر ذاتية 24/7.',
      subtitle:
        'بنية سحابية مستقلة لأتمتة شبكات التبادل الإعلاني: نشر موجي مضاد للحظر، تنظيف تلقائي بعد انتهاء الصلاحية، وعزل كامل عبر بروكسي SOCKS5 وتشفير AES-128.',
      primaryCta: 'ابدأ تجربة 3 أيام مجاناً',
      secondaryCta: 'شاهد العرض الحي',
    },
    about: {
      eyebrow: 'عن AUTOTELE',
      statementPrefix: 'تمنح AutoTele مديري الشبكات الإعلانية',
      statementMuted:
        'محرك نشر سحابي موثوق يجمع بين سرعة الإرسال الموجي، نظافة القنوات التلقائية، وحماية الحسابات بدون أي تعقيد.',
      sub: 'تمت هندسة الخوادم لتعمل على مدار الساعة في معزل تام عن جهازك الشخصي — مع بقاء جلستك محفوظة وجاهزة فور التجديد.',
      metrics: [
        { num: 639, suffix: 'K+', label: 'إعلان منشور فعلياً', sub: 'عمليات بث مؤتمتة عبر السحابة' },
        { num: 530, suffix: 'K+', label: 'عملية مسح وتنظيف', sub: 'إزالة آلية فور انتهاء الوقت' },
        { num: 93.5, suffix: '%', decimals: 1, label: 'معدل نجاح الحملات', sub: 'توزيع موجي يتفادى FloodWait' },
      ],
    },
    oldWay: {
      eyebrow: 'الطريقة التقليدية · THE OLD WAY',
      headline: 'قنواتك لا يجب أن تعتمد على النشر اليدوي.',
      sub: 'مرّر للأسفل لمشاهدة الكرت ثلاثي الأبعاد ينقلب ويكشف الحل البديل لكل تحدٍّ',
      cardLabel: 'AUTOTELE SOLUTION',
      steps: [
        {
          code: '/001',
          num: '01',
          title: 'النشر اليدوي المرهق',
          desc: 'قضاء ساعات يومياً في نسخ المنشورات ولصقها يدوياً قناةً تلو الأخرى مع احتمالية نسيان القنوات المهمة.',
          solutionTitle: 'موجات آلية .يلا',
          solutionSub: 'توزيع ذكي على مئات القنوات بضغطة واحدة وبدون تدخل يدوي.',
          image: ASSETS.wave,
          nodeTag: 'WAVE ENGINE',
        },
        {
          code: '/002',
          num: '02',
          title: 'تراكم الإعلانات المنتهية',
          desc: 'بقاء الإعلانات القديمة داخل قنوات التبادل بعد انتهاء المدة المتفق عليها يضعف التفاعل ويسبب شكاوى الشركاء.',
          solutionTitle: 'منظف TTL الذكي',
          solutionSub: 'مؤقت سحابي يزيل الإعلان تلقائياً بالثانية المحددة بدون أي أثر.',
          image: ASSETS.ttl,
          nodeTag: 'TTL CLEANER',
        },
        {
          code: '/003',
          num: '03',
          title: 'قيود FloodWait وحظر الحسابات',
          desc: 'إرسال عشرات الطلبات المتتالية دفعة واحدة من نفس العنوان يكشف النشاط الآلي ويعرّض حسابك للتقييد.',
          solutionTitle: 'عزل SOCKS5 + AES-128',
          solutionSub: 'نفق بروكسي مستقل لكل حساب وتشفير كامل يحفظ بصمتك الرقمية.',
          image: ASSETS.vault,
          nodeTag: 'ENCLAVE VAULT',
        },
        {
          code: '/004',
          num: '04',
          title: 'توقف الهاتف وفقدان الجلسة',
          desc: 'انقطاع اتصال هاتفك أو انتهاء الاشتراك يجبرك في الأنظمة التقليدية على إعادة ربط الجلسة وضبط القنوات مجدداً.',
          solutionTitle: 'سحابة 24/7 + مزامنة دائمة',
          solutionSub: 'جلستك تبقى محفوظة وتعود للعمل تلقائياً فور التجديد حتى لو هاتفك مغلق.',
          image: ASSETS.cloud,
          nodeTag: 'CLOUD SYNC',
        },
      ],
    },
    isometric: {
      eyebrow: 'تعرّف على AUTOTELE',
      headline: 'طبقة أتمتة سحابية واحدة لإدارة شبكة قنواتك بالكامل.',
      hint: 'حرّك المؤشر على أي كرت لتختبر الإمالة التفاعلية 3D واستكشف كل طبقة',
      tiles: [
        { id: 'wave', title: 'Wave Engine', badge: '.يلا', desc: 'تقسيم الحملات إلى موجات متباعدة لتفادي حدود FloodWait بنسبة نجاح 93.5%.', image: ASSETS.wave },
        { id: 'ttl', title: 'TTL Cleaner', badge: '.مسح', desc: 'حذف تلقائي وفوري للمنشورات المنتهية لضمان نظافة القنوات الشريكة.', image: ASSETS.ttl },
        { id: 'core', title: 'AutoTele Core', badge: '24/7', desc: 'النواة السحابية على AWS & Docker التي تنسق آلاف الحملات دون توقف.', image: ASSETS.heroEmblem },
        { id: 'folders', title: 'Folder Sync', badge: '.تحديث', desc: 'مزامنة مباشرة لمجلدات تليجرام واستيراد القنوات الجديدة في لحظة.', image: ASSETS.cloud },
        { id: 'socks', title: 'SOCKS5 Shield', badge: 'ISOLATED', desc: 'نفق بروكسي مستقل لكل حساب يمنع تداخل البصمات بين المشتركين.', image: ASSETS.vault },
        { id: 'vault', title: 'AES-128 Vault', badge: 'LOCKED', desc: 'تشفير كامل لبيانات الجلسات مع الاحتفاظ بالربط تلقائياً بعد تجديد الاشتراك.', image: ASSETS.vault },
      ],
    },
    modules: {
      eyebrow: 'القدرات الهندسية · CORE MODULES',
      headline: 'امنح كل حملة إعلانية محرك تشغيل سحابي متكامل.',
      items: [
        {
          id: 'wave',
          title: 'محرك الموجات المضاد للحظر',
          desc: 'يوزّع الإرسال على دفعات ذكية بتباعد عشوائي مدروس يتكيّف مع سرعة استجابة تليجرام.',
          tag: 'WAVE PACING',
          image: ASSETS.wave,
        },
        {
          id: 'ttl',
          title: 'التنظيف التلقائي واليدوي',
          desc: 'تحديد عمر بقاء الإعلان بالساعة أو الدقيقة، مع حذف الدورات السابقة قبل إطلاق الدورة الجديدة.',
          tag: 'ZERO LEFTOVERS',
          image: ASSETS.ttl,
        },
        {
          id: 'vault',
          title: 'عزل SOCKS5 وبقاء الجلسة',
          desc: 'تشفير AES-128 للجلسة مع بروكسي مخصص، ولا تُحذف الجلسة أو يُطلب إعادة ربطها عند تجديد الباقة.',
          tag: 'AES-128 VAULT',
          image: ASSETS.vault,
        },
        {
          id: 'cli',
          title: 'الرسائل المحفوظة + السحابة',
          desc: 'تحكم كامل عبر متصفحك أو بأوامر مختصرة مثل .يلا و.حملة مباشرة من داخل تطبيق تليجرام.',
          tag: 'CLOUD SYNC',
          image: ASSETS.cloud,
        },
      ],
    },
    workflows: {
      eyebrow: 'مسارات جاهزة للتشغيل · SAVED MESSAGES CLI',
      headline: 'ابدأ بالأوامر الجاهزة التي تحتاجها يومياً.',
      ctaTop: 'فتح لوحة العميل',
      useTemplate: 'جرّب المحاكاة',
      items: [
        {
          code: '/001',
          cmd: '.يلا',
          icon: 'layers',
          title: 'النشر الموجي الفوري',
          flow: 'منشورك ← موجات آمنة ← 84 قناة ← تنظيف تلقائي',
          userMsg: 'رداً على إعلانك:\n.يلا 2h',
          botReply: 'جاري البث عبر 3 موجات متباعدة. تم ضبط مؤقت المسح التلقائي بعد ساعتين بدقة.',
        },
        {
          code: '/002',
          cmd: '.حملة',
          icon: 'clock',
          title: 'حملات مجدولة متكررة',
          flow: 'جدول زمني ← حذف القديم ← إعادة النشر 24/7',
          userMsg: 'رداً على الإعلان:\n.حملة كل 3 ساعات',
          botReply: 'تم اعتماد الحملة الدورية #1806. يعمل المحرك سحابياً حتى عند إغلاق هاتفك.',
        },
        {
          code: '/003',
          cmd: '.مسح',
          icon: 'trash',
          title: 'تطهير القنوات بضغطة',
          flow: 'قراءة السجل ← تحديد المعرفات ← حذف فوري نظيف',
          userMsg: '.مسح',
          botReply: 'تم تنظيف 64 منشوراً نشطاً من كافة قنوات المجلد خلال 3.8 ثانية بدون أي أثر.',
        },
        {
          code: '/004',
          cmd: '.اولويات',
          icon: 'sparkle',
          title: 'تصدّر القنوات ذات الأولوية',
          flow: 'قائمة VIP ← الموجة الأولى ← أعلى ظهور مبكر',
          userMsg: '.اولويات @vip_exchange @top_deals',
          botReply: 'تم تثبيت القنوات المختارة في صدارة الموجة الأولى لجميع حملاتك القادمة.',
        },
        {
          code: '/005',
          cmd: '.تحديث',
          icon: 'folder',
          title: 'مزامنة مجلدات تليجرام',
          flow: 'Chat Folders ← فحص الصلاحيات ← تحديث آلي',
          userMsg: '.تحديث',
          botReply: 'تم استيراد 12 قناة جديدة وإزالة القنوات المغلقة. المجلد محدّث بالكامل.',
        },
        {
          code: '/006',
          cmd: '.المهام',
          icon: 'terminal',
          title: 'مراقبة الحملات الجارية',
          flow: 'حالة العقد ← عد تنازلي ← إيقاف أو استئناف',
          userMsg: '.المهام',
          botReply: 'يوجد 3 حملات نشطة الآن. الإطلاق القادم بعد 18 دقيقة بنسبة استقرار 100%.',
        },
      ],
    },
    pricing: {
      eyebrow: 'الباقات والأسعار · PRICING',
      headline: 'خطط واضحة مصممة لكل حجم شبكة.',
      sub: 'ابدأ مجاناً لـ 3 أيام، وطوّر باقتك عبر USDT بتفعيل فوري مع بقاء جلستك محفوظة دائماً.',
      plans: [
        {
          id: 'trial',
          code: 'TIER 01',
          name: 'تجربة مجانية',
          price: '$0',
          period: 'لمدة 3 أيام',
          desc: 'اختبار كامل لمحرك النشر الموجي والتنظيف الذكي بدون التزام.',
          features: ['وصول كامل لمحرك النشر', 'أوامر الرسائل المحفوظة', 'تنظيف تلقائي للمنشورات', 'عزل بروكسي SOCKS5'],
          cta: 'ابدأ التجربة المجانية',
          featured: false,
        },
        {
          id: 'biweekly',
          code: 'TIER 02',
          name: 'الخطة النصف شهرية',
          price: '$20',
          period: 'لكل 14 يوماً',
          desc: 'انطلاقة سريعة ومرنة لإدارة حملات التبادل المكثفة.',
          features: ['نشر على جميع المجلدات', 'حملات مجدولة 24/7', 'أولويات القنوات والتقارير', 'الجلسة محفوظة عند التجديد'],
          cta: 'اختر أسبوعين',
          featured: false,
        },
        {
          id: 'monthly',
          code: 'POPULAR',
          name: 'الخطة الاحترافية',
          price: '$40',
          period: 'شهرياً / 30 يوماً',
          desc: 'الخيار المعتمد لمديري القنوات والشبكات الإعلانية النشطة يومياً.',
          features: ['أعلى سرعة توزيع موجي آمن', 'حملات متكررة غير محدودة', 'حذف ذكي ومزامنة المجلدات', 'بروكسي مخصص + دعم أولوية'],
          cta: 'فعّل الخطة الشهرية',
          featured: true,
        },
        {
          id: 'yearly',
          code: 'ENTERPRISE',
          name: 'الباقة السنوية',
          price: '$999',
          period: 'لمدة 365 يوماً',
          desc: 'استقرار مؤسسي متواصل طوال العام لأكبر الشبكات الإعلانية.',
          features: ['تشغيل سحابي لعام كامل', 'أقصى استقرار للجلسات والعقد', 'أولوية موارد الخادم', 'ترقية فورية من لوحة العميل'],
          cta: 'اختر السنوية',
          featured: false,
        },
      ],
    },
    faq: {
      eyebrow: 'الأسئلة الشائعة · FAQ',
      headline: 'ما الذي يقدمه AutoTele فعلياً؟',
      cta: 'ابدأ مجاناً الآن',
      items: [
        {
          q: 'هل يسبب AutoTele حظراً لحسابي في تليجرام؟',
          a: 'لا — كل جلسة تعمل داخل بروكسي SOCKS5 مخصص مع خوارزمية موجات (Wave Engine) تتباعد زمنياً وتمنع تراكم طلبات FloodWait.',
        },
        {
          q: 'ماذا يحدث لجلستي وقنواتي بعد انتهاء مدة الاشتراك؟',
          a: 'تبقى جلستك مشفرة بمفتاح AES-128 ومربوطة بحسابك دون أي مسح. بمجرد تجديد اشتراكك تعود جميع حملاتك وقنواتك للعمل تلقائياً دون إعادة ربط.',
        },
        {
          q: 'هل أحتاج لإبقاء الموبايل أو الكمبيوتر مفتوحاً؟',
          a: 'إطلاقاً. المنظومة مبنية على AWS & Docker Workers وتعمل 24 ساعة سحابياً حتى مع إغلاق جهازك تماماً.',
        },
        {
          q: 'كيف أضيف أكثر من 50 قناة دفعة واحدة؟',
          a: 'ضع قنواتك داخل مجلد تليجرام (Chat Folder) ثم استخدم أمر .تحديث أو زر المزامنة في لوحة التحكم لاستيرادها في ثوانٍ.',
        },
        {
          q: 'هل يمكنني مشاهدة فيديو شرح قبل البدء؟',
          a: 'نعم، اضغط على "شاهد العرض الحي" في أعلى الصفحة لفتح الفيديو العملي الكامل لتشغيل المنصة.',
        },
      ],
    },
    closing: {
      eyebrow: 'جاهز للانطلاق؟',
      headline: 'مشغّل حملاتك القادم يعمل الآن على السحابة.',
      cta: 'ابدأ تجربة 3 أيام مجاناً',
      secondary: 'الدخول للوحة التحكم',
    },
    footer: {
      tagline: 'أتمتة سحابية لقنوات تليجرام بعزل SOCKS5 وتشفير AES-128.',
      copyright: 'AutoTele Cloud Infrastructure. جميع الحقوق محفوظة.',
    },
    modal: {
      demoTitle: 'العرض التفاعلي لمنصة AutoTele',
      close: 'إغلاق',
      simTitle: 'محاكاة حية لأمر الرسائل المحفوظة',
      tryNow: 'تفعيل واستخدام الآن',
    },
  },
  en: {
    pageTitle: 'AutoTele | Autonomous Telegram Cloud Infrastructure',
    nav: {
      about: 'About',
      oldWay: 'The Problem',
      stack: 'Architecture',
      workflows: 'Workflows',
      pricing: 'Pricing',
      faq: 'FAQ',
      login: 'Sign In',
      cta: 'Start Free',
    },
    hero: {
      eyebrow: 'AUTOTELE CLOUD ENGINE',
      headlineLine1: 'Turn complex Telegram exchanges into',
      headlineLine2: 'autonomous 24/7 pipelines.',
      subtitle:
        'Autonomous cloud infrastructure for Telegram ad networks: anti-flood wave distribution, scheduled TTL auto-cleanup, isolated SOCKS5 proxies, and Fernet AES-128 session vaults.',
      primaryCta: 'Start 3-Day Free Trial',
      secondaryCta: 'Watch Live Demo',
    },
    about: {
      eyebrow: 'ABOUT AUTOTELE',
      statementPrefix: 'AutoTele helps Telegram operators',
      statementMuted:
        'automate repetitive broadcasting, purge expired posts cleanly, and scale channel networks without ban anxiety.',
      sub: 'Engineered on isolated cloud workers running 24/7 — keeping your encrypted sessions alive seamlessly even across subscription renewals.',
      metrics: [
        { num: 639, suffix: 'K+', label: 'Publications Delivered', sub: 'Verified automated cloud dispatches' },
        { num: 530, suffix: 'K+', label: 'Scheduled Cleanups', sub: 'Zero leftover clutter in partner channels' },
        { num: 93.5, suffix: '%', decimals: 1, label: 'Campaign Success Rate', sub: 'Adaptive wave pacing avoids FloodWait' },
      ],
    },
    oldWay: {
      eyebrow: 'THE OLD WAY',
      headline: "Your growth shouldn't be manual.",
      sub: 'Scroll to watch the 3D showcase card flip through each autonomous upgrade',
      cardLabel: 'AUTOTELE SOLUTION',
      steps: [
        {
          code: '/001',
          num: '01',
          title: 'Manual copy-paste broadcasting',
          desc: 'Spending hours every day pasting ads across dozens of exchange channels one by one with zero consistency.',
          solutionTitle: 'Wave Engine .يلا',
          solutionSub: 'Adaptive multi-wave dispatch across 100+ channels in one trigger.',
          image: ASSETS.wave,
          nodeTag: 'WAVE ENGINE',
        },
        {
          code: '/002',
          num: '02',
          title: 'Orphaned expired ads left behind',
          desc: 'Forgetting to delete expired posts triggers partner complaints, channel mutes, and messy feeds.',
          solutionTitle: 'Precision TTL Cleaner',
          solutionSub: 'Automated countdown deletion with zero leftover posts.',
          image: ASSETS.ttl,
          nodeTag: 'TTL CLEANER',
        },
        {
          code: '/003',
          num: '03',
          title: 'FloodWait & IP collisions',
          desc: 'Firing rapid bursts from shared IPs triggers Telegram rate limits and sudden account restrictions.',
          solutionTitle: 'SOCKS5 + AES-128 Enclave',
          solutionSub: 'Dedicated proxy tunnel and hardware-grade encrypted session isolation.',
          image: ASSETS.vault,
          nodeTag: 'ENCLAVE VAULT',
        },
        {
          code: '/004',
          num: '04',
          title: 'Offline phones & dropped sessions',
          desc: 'Legacy tools force you to keep devices online or re-authenticate from scratch whenever a plan renews.',
          solutionTitle: '24/7 Cloud + Persistent Auth',
          solutionSub: 'Encrypted sessions stay linked and auto-resume immediately on renewal.',
          image: ASSETS.cloud,
          nodeTag: 'CLOUD SYNC',
        },
      ],
    },
    isometric: {
      eyebrow: 'MEET AUTOTELE',
      headline: 'One automation layer for your entire channel network.',
      hint: 'Hover any card for interactive 3D tilt physics or inspect every layer below',
      tiles: [
        { id: 'wave', title: 'Wave Engine', badge: '.يلا', desc: 'Splits large channel targets into adaptive wave batches achieving 93.5% delivery.', image: ASSETS.wave },
        { id: 'ttl', title: 'TTL Cleaner', badge: '.مسح', desc: 'Automatically purges expired exchange posts on the exact second without leftovers.', image: ASSETS.ttl },
        { id: 'core', title: 'AutoTele Core', badge: '24/7', desc: 'Production AWS + Docker orchestration handling hundreds of thousands of runs.', image: ASSETS.heroEmblem },
        { id: 'folders', title: 'Folder Sync', badge: '.تحديث', desc: 'Syncs native Telegram Chat Folders in one click without manual ID copying.', image: ASSETS.cloud },
        { id: 'socks', title: 'SOCKS5 Shield', badge: 'ISOLATED', desc: 'Dedicated isolated SOCKS5 network tunnel per user session.', image: ASSETS.vault },
        { id: 'vault', title: 'AES-128 Vault', badge: 'LOCKED', desc: 'Fernet encrypted session storage — seamlessly stays connected upon renewal.', image: ASSETS.vault },
      ],
    },
    modules: {
      eyebrow: 'CORE ARCHITECTURE',
      headline: 'Give every campaign precision cloud architecture.',
      items: [
        {
          id: 'wave',
          title: 'Anti-Flood Wave Operator',
          desc: 'Automatically spaces deliveries into human-paced waves so large channel lists never hit rate walls.',
          tag: 'WAVE PACING',
          image: ASSETS.wave,
        },
        {
          id: 'ttl',
          title: 'Zero-Leftover TTL Cleaner',
          desc: 'Tracks every message ID published and cleanly removes expired posts prior to the next cycle.',
          tag: 'AUTO CLEANUP',
          image: ASSETS.ttl,
        },
        {
          id: 'vault',
          title: 'SOCKS5 & Persistent Vault',
          desc: 'Dedicated proxy tunnel and encrypted AES-128 storage that survives plan expiration and resumes on renewal.',
          tag: 'SESSION VAULT',
          image: ASSETS.vault,
        },
        {
          id: 'cli',
          title: 'Saved Messages CLI + Cloud',
          desc: 'Trigger campaigns directly from Telegram Saved Messages or manage fleets inside the web dashboard.',
          tag: 'CLOUD SYNC',
          image: ASSETS.cloud,
        },
      ],
    },
    workflows: {
      eyebrow: 'READY-TO-RUN WORKFLOWS',
      headline: 'Start with the commands your campaigns already need.',
      ctaTop: 'Launch Dashboard',
      useTemplate: 'Preview Flow',
      items: [
        {
          code: '/001',
          cmd: '.يلا',
          icon: 'layers',
          title: 'Instant Wave Broadcast',
          flow: 'Ad Draft -> Safe Waves -> 84 Channels -> Auto-TTL',
          userMsg: 'Reply to your post:\n.يلا 2h',
          botReply: 'Dispatching across 3 paced waves. Auto-cleanup scheduled cleanly for +2 hours.',
        },
        {
          code: '/002',
          cmd: '.حملة',
          icon: 'clock',
          title: 'Recurring Cloud Campaigns',
          flow: 'Cron Interval -> Clean Old Post -> Re-Publish 24/7',
          userMsg: 'Reply to ad:\n.حملة كل 3 ساعات',
          botReply: 'Recurring campaign #1806 active. Cloud workers execute continuously even offline.',
        },
        {
          code: '/003',
          cmd: '.مسح',
          icon: 'trash',
          title: 'One-Command Channel Purge',
          flow: 'Read Ledger -> Fetch Message IDs -> Clean Delete',
          userMsg: '.مسح',
          botReply: 'Cloud purge finished: 64 active posts removed cleanly across your folder in 3.8s.',
        },
        {
          code: '/004',
          cmd: '.اولويات',
          icon: 'sparkle',
          title: 'VIP Channel Prioritization',
          flow: 'Priority List -> Wave 01 Slot -> Peak Visibility',
          userMsg: '.اولويات @vip_exchange @top_deals',
          botReply: 'Pinned selected partners to the head of Wave 01 for all upcoming runs.',
        },
        {
          code: '/005',
          cmd: '.تحديث',
          icon: 'folder',
          title: 'Native Chat Folder Sync',
          flow: 'Telegram Folders -> Permission Check -> Live Sync',
          userMsg: '.تحديث',
          botReply: 'Synced Telegram Chat Folders: 12 new channels added, closed channels pruned.',
        },
        {
          code: '/006',
          cmd: '.المهام',
          icon: 'terminal',
          title: 'Live Task & Queue Control',
          flow: 'Active Workers -> Next Countdown -> Pause / Resume',
          userMsg: '.المهام',
          botReply: '3 active campaigns online. Next automated wave scheduled in 18 minutes.',
        },
      ],
    },
    pricing: {
      eyebrow: 'TRANSPARENT PRICING',
      headline: 'Built to scale with your channel footprint.',
      sub: 'Start with a 3-day free trial and upgrade via USDT with instant activation and persistent sessions.',
      plans: [
        {
          id: 'trial',
          code: 'TIER 01',
          name: 'Free Trial',
          price: '$0',
          period: 'for 3 days',
          desc: 'Full access to wave publishing and auto-TTL cleanup with zero commitment.',
          features: ['Full cloud wave engine', 'Saved Messages commands', 'Automated TTL deletion', 'SOCKS5 proxy isolation'],
          cta: 'Start Free Trial',
          featured: false,
        },
        {
          id: 'biweekly',
          code: 'TIER 02',
          name: 'Biweekly Starter',
          price: '$20',
          period: 'per 14 days',
          desc: 'Agile 2-week pass built for focused ad exchange sprints.',
          features: ['Unlimited folder dispatches', '24/7 scheduled campaigns', 'Priority channel ordering', 'Session preserved on renewal'],
          cta: 'Choose Biweekly',
          featured: false,
        },
        {
          id: 'monthly',
          code: 'MOST POPULAR',
          name: 'Pro Operator',
          price: '$40',
          period: 'per 30 days',
          desc: 'The standard tier for full-time Telegram exchange managers and ad networks.',
          features: ['Peak anti-flood wave pacing', 'Unlimited recurring schedules', 'Smart cleanup + folder sync', 'Dedicated SOCKS5 + priority'],
          cta: 'Activate Pro Monthly',
          featured: true,
        },
        {
          id: 'yearly',
          code: 'ENTERPRISE',
          name: 'Annual Fleet',
          price: '$999',
          period: 'per 365 days',
          desc: 'Uninterrupted year-round infrastructure for high-volume operators.',
          features: ['Full 12-month uptime', 'Maximum session & node stability', 'Priority cloud throughput', 'Instant dashboard upgrade'],
          cta: 'Choose Annual',
          featured: false,
        },
      ],
    },
    faq: {
      eyebrow: 'FAQ',
      headline: 'Everything you need to know.',
      cta: 'Start Free Trial',
      items: [
        {
          q: 'Does AutoTele risk banning my Telegram account?',
          a: 'No — every user runs inside an isolated SOCKS5 network tunnel combined with adaptive wave pacing that eliminates rapid-fire FloodWait spikes.',
        },
        {
          q: 'What happens to my linked Telegram session when my plan expires?',
          a: 'Your AES-128 encrypted session remains safely stored and linked. As soon as you renew, all campaigns and channels resume automatically without re-authenticating.',
        },
        {
          q: 'Do I have to keep my phone or laptop powered on?',
          a: 'Never. Campaigns and TTL cleanup jobs execute 24/7 inside isolated Docker workers on AWS.',
        },
        {
          q: 'How do I import 50+ exchange channels quickly?',
          a: 'Simply group your channels in a Telegram Chat Folder and run .تحديث or click Sync in the web dashboard.',
        },
        {
          q: 'Can I preview a full walkthrough before signing up?',
          a: 'Yes — click "Watch Live Demo" at the top of the page to launch the full platform video walkthrough.',
        },
      ],
    },
    closing: {
      eyebrow: 'READY TO AUTOMATE?',
      headline: 'Your next channel operator is already on the cloud.',
      cta: 'Start 3-Day Free Trial',
      secondary: 'Open Client Dashboard',
    },
    footer: {
      tagline: 'Autonomous Telegram cloud automation with SOCKS5 isolation & AES-128 vaults.',
      copyright: 'AutoTele Cloud Infrastructure. All rights reserved.',
    },
    modal: {
      demoTitle: 'AutoTele Live Platform Walkthrough',
      close: 'Close',
      simTitle: 'Saved Messages Live Simulation',
      tryNow: 'Launch & Activate Now',
    },
  },
};

const goToApp = (planKey) => {
  if (planKey) {
    window.location.href = `app.html?plan=${encodeURIComponent(planKey)}`;
  } else {
    window.location.href = 'app.html';
  }
};

const renderWorkflowIcon = (key) => {
  if (key === 'layers') return <Icons.Layers className="w-4 h-4" />;
  if (key === 'clock') return <Icons.Clock className="w-4 h-4" />;
  if (key === 'trash') return <Icons.Trash className="w-4 h-4" />;
  if (key === 'sparkle') return <Icons.Sparkle className="w-4 h-4" />;
  if (key === 'folder') return <Icons.FolderSync className="w-4 h-4" />;
  return <Icons.Terminal className="w-4 h-4" />;
};

/* -------------------------------------------------------------------------- */
/* Hero Emblem using Generated Apple Titanium Torus Artwork                   */
/* -------------------------------------------------------------------------- */
const HeroAppleSculpture = () => (
  <div className="relative w-44 h-44 sm:w-52 sm:h-52 mx-auto flex items-center justify-center" data-hero-emblem>
    <div className="absolute inset-4 rounded-full bg-sky-300/15 blur-2xl pointer-events-none" />
    <TiltCard
      maxTiltX={10}
      maxTiltY={10}
      className="relative z-10 w-40 h-40 sm:w-48 sm:h-48 rounded-full liquid-glass p-2 flex items-center justify-center overflow-hidden"
    >
      <div className="w-full h-full rounded-full overflow-hidden bg-[#060709]">
        <img
          src={ASSETS.heroEmblem}
          alt="AutoTele Hardware Engine"
          className="w-full h-full object-cover scale-105 animate-float-slow"
        />
      </div>
    </TiltCard>
  </div>
);

/* -------------------------------------------------------------------------- */
/* Swiss / Rico Radial Ruler Orbital Scale (Ref: pin.it/3DFlEJhhb)            */
/* -------------------------------------------------------------------------- */
const OrbitalRulerArc = ({ steps, activeStep }) => {
  const stepAngle = 21;
  const minorCount = 3;
  const cx = 315;
  const cy = 245;
  const radius = 170;

  const totalMinorSpan = (steps.length - 1) * (minorCount + 1);
  const ticks = [];
  for (let i = -4; i <= totalMinorSpan + 4; i++) {
    const stepIdx = i / (minorCount + 1);
    const isMajor = Number.isInteger(stepIdx) && stepIdx >= 0 && stepIdx < steps.length;
    const baseAngle = 180 + (stepIdx - activeStep) * stepAngle;
    const dist = Math.abs(stepIdx - activeStep);
    const opacity = Math.max(0.14, 1 - dist * 0.38);
    ticks.push({
      key: i,
      angle: baseAngle,
      isMajor,
      isActive: isMajor && stepIdx === activeStep,
      label: isMajor ? `${steps[stepIdx].num} ${steps[stepIdx].nodeTag}` : null,
      opacity,
    });
  }

  return (
    <div className="hidden xl:block relative w-52 h-[490px] shrink-0 select-none overflow-hidden" dir="ltr">
      <svg viewBox="0 0 215 490" className="w-full h-full">
        {/* Static Horizontal Read-Head Indicator at Focal Slot */}
        <line x1="150" y1={cy} x2="188" y2={cy} stroke="#57c1ff" strokeWidth="1.5" />
        <circle cx="192" cy={cy} r="3" fill="#57c1ff" />

        {ticks.map((tk) => {
          const rad = (tk.angle * Math.PI) / 180;
          const xOuter = cx + Math.cos(rad) * radius;
          const yOuter = cy + Math.sin(rad) * radius;
          const len = tk.isMajor ? 22 : 11;
          const xInner = cx + Math.cos(rad) * (radius - len);
          const yInner = cy + Math.sin(rad) * (radius - len);
          return (
            <g key={tk.key} style={{ opacity: tk.opacity, transition: 'all 0.6s cubic-bezier(0.22,1,0.36,1)' }}>
              <line
                x1={xOuter}
                y1={yOuter}
                x2={xInner}
                y2={yInner}
                stroke={tk.isActive ? '#ffffff' : 'rgba(255,255,255,0.55)'}
                strokeWidth={tk.isMajor ? 1.5 : 1}
              />
              {tk.label && (
                <text
                  x={xOuter - 10}
                  y={yOuter + 3.5}
                  textAnchor="end"
                  fill={tk.isActive ? '#ffffff' : 'rgba(255,255,255,0.48)'}
                  fontSize="9.5"
                  fontFamily="JetBrains Mono, monospace"
                  fontWeight={tk.isActive ? '700' : '400'}
                >
                  {tk.label}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* 3D Flipping Showcase Card (Replaces Plain Circle in "THE OLD WAY")         */
/* -------------------------------------------------------------------------- */
const OldWayFlipCard = ({ steps, activeStep, progress, cardLabel, isRtl }) => {
  // Even indices (0, 2) display on front face; odd indices (1, 3) display on back face
  // Flipping rotateY(step * 180deg) reveals the opposite face cleanly every single step!
  const frontStep = activeStep % 2 === 0 ? steps[activeStep] : steps[Math.max(0, activeStep - 1)];
  const backStep = activeStep % 2 === 1 ? steps[activeStep] : steps[Math.min(steps.length - 1, activeStep + 1)];

  const renderFaceContent = (step) => (
    <div className="relative w-full h-full rounded-[24px] overflow-hidden border border-white/20 bg-[#08090c] shadow-[0_32px_90px_rgba(0,0,0,0.9)] flex flex-col justify-between">
      {/* Generated / Rendered Apple 3D Artwork Backdrop */}
      <img
        src={step.image}
        alt={step.solutionTitle}
        className="absolute inset-0 w-full h-full object-cover scale-105 opacity-90"
      />
      {/* Refined top/bottom readability vignette */}
      <div className="absolute inset-0 bg-gradient-to-b from-black/65 via-transparent to-black/90 pointer-events-none" />

      {/* Top Glass Header Strip */}
      <div className="relative z-10 flex items-center justify-between px-6 pt-6">
        <span className="font-mono text-[11px] tracking-[0.2em] uppercase px-3 py-1 rounded-full bg-white/10 backdrop-blur-md border border-white/15 text-white">
          {step.nodeTag}
        </span>
        <span className="font-heading text-3xl sm:text-4xl font-black text-white/90 tabular-nums" dir="ltr">
          {step.num}
        </span>
      </div>

      {/* Bottom Apple Editorial Caption Overlay */}
      <div className="relative z-10 p-6 sm:p-7 space-y-2.5">
        <div className="inline-flex items-center gap-2 font-mono text-[10px] tracking-widest uppercase text-[#57c1ff]">
          <span className="w-1.5 h-1.5 rounded-full bg-[#57c1ff]" />
          <span>{cardLabel}</span>
        </div>
        <h3 className="font-heading text-2xl sm:text-[1.65rem] font-extrabold text-white leading-tight">
          {step.solutionTitle}
        </h3>
        <p className="text-xs sm:text-sm text-[#d4d8e0] leading-relaxed">
          {step.solutionSub}
        </p>

        {/* Step Indicator Bars */}
        <div className="pt-3 flex items-center gap-2" dir="ltr">
          {steps.map((s, idx) => (
            <span
              key={s.code}
              className={`h-1 rounded-full transition-all duration-300 ${
                idx === activeStep ? 'w-8 bg-white' : 'w-3 bg-white/25'
              }`}
            />
          ))}
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex flex-col items-center justify-center w-full">
      <div className="flex items-center justify-center gap-3 w-full">
        <OrbitalRulerArc steps={steps} activeStep={activeStep} />
        <TiltCard maxTiltX={7} maxTiltY={8} className="w-full max-w-[380px] rounded-[24px]">
          <div className="flip-perspective w-full h-[450px] sm:h-[490px]" data-testid="flip-showcase">
            <div
              className="flip-inner"
              data-flip-deg={activeStep * 180}
              style={{ transform: `rotateY(${activeStep * 180}deg)` }}
            >
              <div className="flip-face">{renderFaceContent(frontStep)}</div>
              <div className="flip-face flip-face-back">{renderFaceContent(backStep)}</div>
            </div>
          </div>
        </TiltCard>
      </div>

      {/* Scrub Progress Rail */}
      <div className="w-full max-w-[320px] mt-6 space-y-2">
        <div className="h-0.5 w-full bg-white/10 rounded-full overflow-hidden">
          <div
            className="h-full bg-white transition-all duration-150"
            style={{ width: `${Math.max(16, Math.round(progress * 100 || (activeStep + 1) * 25))}%` }}
          />
        </div>
        <div className="flex justify-between font-mono text-[10px] text-[#767c89]" dir="ltr">
          <span>01</span>
          <span>02</span>
          <span>03</span>
          <span>04</span>
        </div>
      </div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* Isometric Layered Stack Component ("Meet AutoTele")                        */
/* -------------------------------------------------------------------------- */
const IsometricStack = ({ tiles, activeTileId, onSelectTile }) => {
  const layoutCoords = [
    { id: 'wave', cx: 0, cy: -84, speed: 0.1 },
    { id: 'ttl', cx: -102, cy: -28, speed: 0.14 },
    { id: 'folders', cx: 102, cy: -28, speed: 0.14 },
    { id: 'core', cx: 0, cy: 28, speed: 0.06, centerHero: true },
    { id: 'socks', cx: -102, cy: 84, speed: 0.18 },
    { id: 'vault', cx: 102, cy: 84, speed: 0.18 },
  ];

  const tileById = {};
  tiles.forEach((t) => {
    tileById[t.id] = t;
  });

  const activeTile = tileById[activeTileId] || tiles[2];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
      {/* Isometric Visual Stage */}
      <div className="lg:col-span-7 relative h-[360px] sm:h-[420px] flex items-center justify-center select-none" data-parallax-section>
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(255,255,255,0.06)_0%,transparent_62%)] pointer-events-none" />
        <div className="relative w-full max-w-[460px] h-full flex items-center justify-center">
          {layoutCoords.map((pos) => {
            const tile = tileById[pos.id];
            const isSelected = activeTileId === pos.id;
            const isCore = Boolean(pos.centerHero);
            return (
              <button
                key={pos.id}
                type="button"
                data-parallax-layer
                data-parallax-speed={pos.speed}
                onMouseEnter={() => onSelectTile(pos.id)}
                onClick={() => onSelectTile(pos.id)}
                style={{
                  transform: `translate(${pos.cx}px, ${pos.cy}px) rotateX(54deg) rotateZ(-42deg)`,
                }}
                className={`absolute w-28 h-28 sm:w-32 sm:h-32 rounded-2xl transition-all duration-300 cursor-pointer flex flex-col items-center justify-center gap-1.5 shadow-[0_24px_50px_rgba(0,0,0,0.75)] ${
                  isCore
                    ? 'bg-gradient-to-br from-white to-[#dfe4ec] text-[#060709] border border-white z-20 ring-4 ring-white/25'
                    : isSelected
                    ? 'liquid-glass text-white z-30'
                    : 'liquid-glass-subtle text-[#d2d7e0] hover:border-white/35 z-10'
                }`}
              >
                <span
                  className={`font-mono text-[10px] px-2 py-0.5 rounded-full border ${
                    isCore
                      ? 'bg-[#060709] text-white border-[#060709]'
                      : isSelected
                      ? 'bg-white/15 text-white border-white/30'
                      : 'bg-white/5 text-[#767c89] border-white/10'
                  }`}
                  dir="ltr"
                >
                  {tile.badge}
                </span>
                <span className="font-mono text-xs font-bold tracking-tight">{tile.title}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Layer Inspector Card with Apple 3D Artwork & TiltCard */}
      <div className="lg:col-span-5">
        <TiltCard className="arch-card rounded-2xl p-6 sm:p-7 space-y-5">
          <div className="flex items-center justify-between gap-3">
            <span className="font-mono text-xs px-3 py-1 rounded-full bg-white/10 border border-white/15 text-white" dir="ltr">
              {activeTile.badge}
            </span>
            <span className="font-mono text-[11px] text-[#767c89]">LAYER INSPECTOR</span>
          </div>

          <div className="flex items-center gap-4">
            <div className="w-20 h-20 rounded-xl overflow-hidden border border-white/15 bg-[#060709] shrink-0">
              <img src={activeTile.image} alt={activeTile.title} className="w-full h-full object-cover" />
            </div>
            <div>
              <h3 className="font-heading text-xl font-bold text-white mb-1">{activeTile.title}</h3>
              <p className="text-xs sm:text-sm text-[#b4b9c4] leading-relaxed">
                {activeTile.desc}
              </p>
            </div>
          </div>

          <div className="pt-4 border-t border-white/10 grid grid-cols-3 gap-2">
            {tiles.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => onSelectTile(t.id)}
                className={`px-2.5 py-2 rounded-lg font-mono text-[11px] border transition-colors cursor-pointer truncate ${
                  t.id === activeTile.id
                    ? 'bg-white text-[#060709] border-white font-bold'
                    : 'bg-white/[0.03] text-[#767c89] border-white/10 hover:text-white'
                }`}
              >
                {t.title}
              </button>
            ))}
          </div>
        </TiltCard>
      </div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* Interactive Modal (Demo Video OR Workflow Simulation)                      */
/* -------------------------------------------------------------------------- */
const ModalDialog = ({ open, onClose, title, children }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/70 backdrop-blur-xl">
      <div className="w-full max-w-3xl rounded-[28px] liquid-glass overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/10">
          <span className="font-heading text-sm sm:text-base font-bold text-white">{title}</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg border border-white/10 text-[#b4b9c4] hover:text-white hover:bg-white/5 cursor-pointer"
          >
            <Icons.Close className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5 sm:p-6">{children}</div>
      </div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* Main Bilingual Awwwards Landing App                                        */
/* -------------------------------------------------------------------------- */
const AutoTeleAwwwardsLanding = () => {
  const [lang, setLang] = useState('ar');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [activeOldStep, setActiveOldStep] = useState(0);
  const [oldWayProgress, setOldWayProgress] = useState(0);
  const [activeIsoTile, setActiveIsoTile] = useState('core');
  const [openFaq, setOpenFaq] = useState(0);
  const [demoModalOpen, setDemoModalOpen] = useState(false);
  const [simWorkflow, setSimWorkflow] = useState(null);

  const rootRef = useRef(null);
  const lenisRef = useRef(null);

  const t = COPY[lang];
  const isRtl = lang === 'ar';

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = isRtl ? 'rtl' : 'ltr';
    document.title = t.pageTitle;
  }, [lang, isRtl, t.pageTitle]);

  /* Lenis Smooth Scroll Initialization */
  useEffect(() => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion || typeof window.Lenis === 'undefined' || typeof window.gsap === 'undefined') {
      return undefined;
    }

    const gsap = window.gsap;
    const ScrollTrigger = window.ScrollTrigger;
    gsap.registerPlugin(ScrollTrigger);

    const lenis = new window.Lenis({
      lerp: 0.085,
      smoothWheel: true,
      wheelMultiplier: 0.95,
    });
    lenisRef.current = lenis;

    const onScroll = () => ScrollTrigger.update();
    lenis.on('scroll', onScroll);

    const tickerFn = (time) => {
      lenis.raf(time * 1000);
    };
    gsap.ticker.add(tickerFn);
    gsap.ticker.lagSmoothing(0);

    return () => {
      lenis.off('scroll', onScroll);
      gsap.ticker.remove(tickerFn);
      lenis.destroy();
      lenisRef.current = null;
    };
  }, []);

  /* GSAP + ScrollTrigger Motion Choreography */
  useEffect(() => {
    if (typeof window.gsap === 'undefined' || typeof window.ScrollTrigger === 'undefined') {
      return undefined;
    }
    const gsap = window.gsap;
    const ScrollTrigger = window.ScrollTrigger;
    gsap.registerPlugin(ScrollTrigger);

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const ctx = gsap.context(() => {
      if (!reduceMotion) {
        gsap.from('[data-hero-anim]', {
          y: 28,
          autoAlpha: 0,
          duration: 0.9,
          ease: 'power4.out',
          stagger: 0.08,
          clearProps: 'transform,opacity,visibility',
        });

        gsap.to('[data-hero-dunes]', {
          yPercent: -22,
          ease: 'none',
          scrollTrigger: {
            trigger: '[data-hero-section]',
            start: 'top top',
            end: 'bottom top',
            scrub: 0.9,
          },
        });

        gsap.to('[data-hero-emblem]', {
          yPercent: 24,
          scale: 0.9,
          ease: 'none',
          scrollTrigger: {
            trigger: '[data-hero-section]',
            start: 'top top',
            end: 'bottom top',
            scrub: 0.9,
          },
        });

        gsap.utils.toArray('[data-parallax-layer]').forEach((layer) => {
          const speed = Number(layer.getAttribute('data-parallax-speed') || 0.14);
          const parent = layer.closest('[data-parallax-section]') || layer;
          gsap.to(layer, {
            y: () => -window.innerHeight * speed,
            ease: 'none',
            scrollTrigger: {
              trigger: parent,
              start: 'top bottom',
              end: 'bottom top',
              scrub: 1.1,
              invalidateOnRefresh: true,
            },
          });
        });

        gsap.utils.toArray('[data-reveal]').forEach((el) => {
          gsap.fromTo(
            el,
            { y: 32, autoAlpha: 0 },
            {
              y: 0,
              autoAlpha: 1,
              duration: 0.85,
              ease: 'power3.out',
              once: true,
              scrollTrigger: {
                trigger: el,
                start: 'top 86%',
                once: true,
              },
            }
          );
        });
      }

      gsap.utils.toArray('[data-count-to]').forEach((el) => {
        const target = Number(el.getAttribute('data-count-to'));
        const decimals = Number(el.getAttribute('data-count-decimals') || 0);
        const obj = { val: 0 };
        ScrollTrigger.create({
          trigger: el,
          start: 'top 88%',
          once: true,
          onEnter: () => {
            gsap.to(obj, {
              val: target,
              duration: 1.4,
              ease: 'power3.out',
              onUpdate: () => {
                el.textContent = decimals > 0 ? obj.val.toFixed(decimals) : Math.round(obj.val).toString();
              },
            });
          },
        });
      });

      /* THE OLD WAY — Pinned Scroll-Jacking Story Scene (Desktop >= 1024px) */
      const mm = gsap.matchMedia();
      mm.add('(min-width: 1024px)', () => {
        ScrollTrigger.create({
          trigger: '[data-old-way-pin]',
          start: 'top top',
          end: '+=1900',
          pin: true,
          scrub: 0.6,
          anticipatePin: 1,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            const p = self.progress;
            setOldWayProgress(p);
            const idx = Math.min(3, Math.floor(p * 3.999));
            setActiveOldStep((prev) => (prev === idx ? prev : idx));
          },
        });
      });
    }, rootRef);

    const refreshId = setTimeout(() => {
      ScrollTrigger.refresh();
    }, 120);

    return () => {
      clearTimeout(refreshId);
      ctx.revert();
    };
  }, [lang]);

  const toggleLanguage = () => {
    setLang((prev) => (prev === 'ar' ? 'en' : 'ar'));
  };

  const scrollToSection = (id) => {
    setMobileMenuOpen(false);
    const el = document.getElementById(id);
    if (!el) return;
    if (lenisRef.current) {
      lenisRef.current.scrollTo(el, { offset: -20 });
    } else {
      el.scrollIntoView({ behavior: 'smooth' });
    }
  };

  return (
    <div ref={rootRef} className="min-h-screen text-[#f4f5f7] relative">
      {/* Persistent Atmospheric Refracting Liquid Backdrop */}
      <div className="liquid-backdrop" />

      {/* 1. Floating Liquid Glass Pill Navigation Bar */}
      <header className="fixed top-4 inset-x-0 z-50 px-4 sm:px-6 pointer-events-none">
        <div className="max-w-5xl mx-auto h-12 sm:h-14 px-3 sm:px-5 rounded-full liquid-glass flex items-center justify-between gap-3 pointer-events-auto">
          <a href="#" className="flex items-center gap-2.5 shrink-0">
            <div className="w-7 h-7 rounded-full bg-white/10 border border-white/15 p-1 flex items-center justify-center">
              <img src="logo.png" alt="AutoTele" className="w-full h-full object-contain" />
            </div>
            <span className="font-heading font-extrabold text-sm sm:text-base tracking-tight text-white">
              AutoTele
            </span>
          </a>

          <nav className="hidden lg:flex items-center gap-5 text-xs font-medium text-[#b4b9c4]">
            <button type="button" onClick={() => scrollToSection('about')} className="hover:text-white transition-colors cursor-pointer">
              {t.nav.about}
            </button>
            <button type="button" onClick={() => scrollToSection('old-way')} className="hover:text-white transition-colors cursor-pointer">
              {t.nav.oldWay}
            </button>
            <button type="button" onClick={() => scrollToSection('isometric')} className="hover:text-white transition-colors cursor-pointer">
              {t.nav.stack}
            </button>
            <button type="button" onClick={() => scrollToSection('workflows')} className="hover:text-white transition-colors cursor-pointer">
              {t.nav.workflows}
            </button>
            <button type="button" onClick={() => scrollToSection('pricing')} className="hover:text-white transition-colors cursor-pointer">
              {t.nav.pricing}
            </button>
            <button type="button" onClick={() => scrollToSection('faq')} className="hover:text-white transition-colors cursor-pointer">
              {t.nav.faq}
            </button>
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleLanguage}
              aria-label="Switch language"
              data-testid="lang-toggle"
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-full border border-white/15 bg-white/[0.04] hover:bg-white/[0.1] text-[11px] font-mono text-[#f4f5f7] transition-colors cursor-pointer"
            >
              <Icons.Globe className="w-3.5 h-3.5 text-[#b4b9c4]" />
              <span>{lang === 'ar' ? 'EN' : 'عربي'}</span>
            </button>

            <button
              type="button"
              onClick={() => goToApp()}
              className="hidden sm:inline-flex px-3 py-1.5 text-xs font-medium text-[#b4b9c4] hover:text-white transition-colors cursor-pointer"
            >
              {t.nav.login}
            </button>

            <button
              type="button"
              onClick={() => goToApp('trial')}
              className="pill-white px-4 py-1.5 text-xs cursor-pointer"
            >
              {t.nav.cta}
            </button>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label="Menu"
              className="lg:hidden p-1.5 rounded-full border border-white/15 bg-white/5 text-white cursor-pointer"
            >
              {mobileMenuOpen ? <Icons.Close className="w-4 h-4" /> : <Icons.Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <div className="lg:hidden max-w-5xl mx-auto mt-2 rounded-[24px] liquid-glass p-4 space-y-2 pointer-events-auto">
            {[
              { id: 'about', label: t.nav.about },
              { id: 'old-way', label: t.nav.oldWay },
              { id: 'isometric', label: t.nav.stack },
              { id: 'workflows', label: t.nav.workflows },
              { id: 'pricing', label: t.nav.pricing },
              { id: 'faq', label: t.nav.faq },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => scrollToSection(item.id)}
                className="w-full text-start px-3 py-2 rounded-xl text-sm text-[#b4b9c4] hover:bg-white/5 hover:text-white cursor-pointer"
              >
                {item.label}
              </button>
            ))}
            <button
              type="button"
              onClick={() => goToApp()}
              className="w-full py-2.5 rounded-full border border-white/15 bg-white/5 text-xs font-semibold text-white cursor-pointer"
            >
              {t.nav.login}
            </button>
          </div>
        )}
      </header>

      <main className="relative z-10">
        {/* 2. MISTY HORIZON HERO WITH GENERATED APPLE 3D SCULPTURE */}
        <section
          data-hero-section
          className="relative min-h-[100dvh] mist-hero-sky flex flex-col items-center justify-center overflow-hidden pt-24 pb-32 px-5 sm:px-8"
        >
          <div className="absolute inset-0 mist-clouds-overlay pointer-events-none" />
          <div className="absolute inset-0 grain-layer pointer-events-none" />

          <div className="relative z-20 max-w-3xl mx-auto text-center space-y-6">
            <div data-hero-anim>
              <HeroAppleSculpture />
            </div>

            <div data-hero-anim>
              <span className="inline-block font-mono text-[11px] tracking-[0.22em] uppercase text-[#d8dce3]/85">
                {t.hero.eyebrow}
              </span>
            </div>

            <h1
              data-hero-anim
              className={`font-heading text-3xl sm:text-5xl lg:text-[3.5rem] font-extrabold text-white tracking-tight ${
                isRtl ? 'leading-[1.32]' : 'leading-[1.12]'
              }`}
            >
              {t.hero.headlineLine1}
              <span className="block text-[#d6dce5] mt-1">{t.hero.headlineLine2}</span>
            </h1>

            <p
              data-hero-anim
              className="text-sm sm:text-base text-[#d2d7df]/85 max-w-2xl mx-auto leading-relaxed"
            >
              {t.hero.subtitle}
            </p>

            <div
              data-hero-anim
              className="flex flex-col sm:flex-row items-center justify-center gap-3 pt-2"
            >
              <button
                type="button"
                onClick={() => goToApp('trial')}
                className="pill-white w-full sm:w-auto px-7 py-3.5 text-sm inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                <span>{t.hero.primaryCta}</span>
                {isRtl ? <Icons.ArrowLeft className="w-4 h-4" /> : <Icons.ArrowRight className="w-4 h-4" />}
              </button>

              <button
                type="button"
                onClick={() => setDemoModalOpen(true)}
                className="pill-glass w-full sm:w-auto px-6 py-3.5 text-sm inline-flex items-center justify-center gap-2 cursor-pointer"
              >
                <Icons.Play className="w-3.5 h-3.5" />
                <span>{t.hero.secondaryCta}</span>
              </button>
            </div>
          </div>

          <div
            data-hero-dunes
            className="absolute inset-x-0 -bottom-6 h-56 sm:h-72 pointer-events-none z-10"
          >
            <svg viewBox="0 0 1440 320" preserveAspectRatio="none" className="w-full h-full">
              <defs>
                <linearGradient id="duneRidge" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#1b1e25" />
                  <stop offset="45%" stopColor="#0b0c10" />
                  <stop offset="100%" stopColor="#060709" />
                </linearGradient>
              </defs>
              <path
                fill="url(#duneRidge)"
                d="M0,210 C220,108 420,104 680,184 C940,264 1160,106 1440,158 L1440,320 L0,320 Z"
              />
              <path
                fill="none"
                stroke="rgba(255,255,255,0.22)"
                strokeWidth="1.5"
                d="M0,210 C220,108 420,104 680,184 C940,264 1160,106 1440,158"
              />
              <path
                fill="#07090d"
                fillOpacity="0.92"
                d="M0,256 C320,175 560,252 880,198 C1120,156 1290,214 1440,202 L1440,320 L0,320 Z"
              />
            </svg>
          </div>
        </section>

        {/* 3. ABOUT + VISIONOS LIQUID GLASS METRIC WINDOW */}
        <section id="about" className="relative bg-transparent py-24 sm:py-32 px-5 sm:px-8">
          <div className="max-w-6xl mx-auto rounded-[28px] liquid-glass p-7 sm:p-12">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start mb-12" data-reveal>
              <div className="lg:col-span-4">
                <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full liquid-glass-subtle font-mono text-[11px] tracking-[0.2em] text-[#b4b9c4] uppercase">
                  {t.about.eyebrow}
                </span>
              </div>
              <div className="lg:col-span-8 space-y-5">
                <h2
                  className={`font-heading text-2xl sm:text-3xl lg:text-[2.25rem] font-bold text-white ${
                    isRtl ? 'leading-[1.52]' : 'leading-[1.25]'
                  }`}
                >
                  {t.about.statementPrefix}{' '}
                  <span className="text-[#c0c6d2]">{t.about.statementMuted}</span>
                </h2>
                <p className="text-sm sm:text-base text-[#a2a8b4] max-w-2xl leading-relaxed">
                  {t.about.sub}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2" data-reveal>
              {t.about.metrics.map((m, mIdx) => {
                const accents = [
                  'from-amber-300/20 to-amber-500/5 border-amber-300/30',
                  'from-sky-300/20 to-sky-500/5 border-sky-300/30',
                  'from-emerald-300/20 to-emerald-500/5 border-emerald-300/30',
                ];
                return (
                  <TiltCard
                    key={m.label}
                    maxTiltX={5}
                    maxTiltY={6}
                    className={`rounded-[22px] liquid-glass-subtle bg-gradient-to-br ${accents[mIdx % 3]} p-6 space-y-2.5`}
                  >
                    <div className="font-mono text-[11px] tracking-wider text-[#d4d8e2]/85 uppercase">
                      {m.label}
                    </div>
                    <div className="font-heading text-4xl sm:text-5xl font-extrabold text-white tabular-nums leading-none">
                      <span className="inline-flex items-baseline" dir="ltr">
                        <span data-count-to={m.num} data-count-decimals={m.decimals || 0}>
                          {m.num}
                        </span>
                        <span className="text-2xl sm:text-3xl font-normal text-white/75 ml-1">
                          {m.suffix}
                        </span>
                      </span>
                    </div>
                    <div className="text-xs text-[#c7ccd6] pt-1">{m.sub}</div>
                  </TiltCard>
                );
              })}
            </div>
          </div>
        </section>

        {/* 4. THE OLD WAY — PINNED SCROLL-JACKING + SWISS RULER + 3D FLIPPING LIQUID CARD */}
        <section
          id="old-way"
          data-old-way-pin
          className="relative min-h-[100dvh] bg-transparent border-t border-white/[0.08] py-20 lg:py-24 px-5 sm:px-8 flex flex-col justify-center overflow-hidden"
        >
          <div className="max-w-6xl mx-auto w-full">
            <div className="text-center max-w-2xl mx-auto mb-10 lg:mb-12 space-y-3">
              <span className="font-mono text-[11px] tracking-[0.22em] text-[#767c89] uppercase">
                {t.oldWay.eyebrow}
              </span>
              <h2 className={`font-heading text-3xl sm:text-5xl font-extrabold text-white ${isRtl ? 'leading-[1.3]' : 'leading-tight'}`}>
                {t.oldWay.headline}
              </h2>
              <p className="text-xs sm:text-sm text-[#767c89]">{t.oldWay.sub}</p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
              {/* Step Tilt Cards */}
              <div className="lg:col-span-6 space-y-3" data-testid="old-way-steps">
                {t.oldWay.steps.map((step, idx) => {
                  const isActive = idx === activeOldStep;
                  return (
                    <TiltCard
                      key={step.code}
                      as="button"
                      type="button"
                      maxTiltX={4}
                      maxTiltY={5}
                      onClick={() => setActiveOldStep(idx)}
                      data-old-step={idx}
                      className={`w-full text-start p-4 sm:p-5 rounded-2xl transition-all duration-300 cursor-pointer flex items-center gap-4 ${
                        isActive
                          ? 'liquid-glass'
                          : 'liquid-glass-subtle opacity-60 hover:opacity-95'
                      }`}
                    >
                      <div className="w-12 h-12 rounded-xl overflow-hidden border border-white/15 bg-[#060709] shrink-0">
                        <img src={step.image} alt={step.title} className="w-full h-full object-cover" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <div className="flex items-center gap-2.5">
                            <span className={`font-mono text-xs ${isActive ? 'text-[#57c1ff]' : 'text-[#767c89]'}`} dir="ltr">
                              {step.code}
                            </span>
                            <span className="font-heading text-sm sm:text-base font-bold text-white truncate">
                              {step.title}
                            </span>
                          </div>
                          {isActive && (
                            <span className="hidden sm:inline-block font-mono text-[10px] px-2 py-0.5 rounded-full bg-white/10 text-white shrink-0">
                              {step.nodeTag}
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-[#b4b9c4] leading-relaxed line-clamp-2">
                          {step.desc}
                        </p>
                      </div>
                    </TiltCard>
                  );
                })}
              </div>

              {/* 3D Flipping Card Stage */}
              <div className="lg:col-span-6">
                <OldWayFlipCard
                  steps={t.oldWay.steps}
                  activeStep={activeOldStep}
                  progress={oldWayProgress}
                  cardLabel={t.oldWay.cardLabel}
                  isRtl={isRtl}
                />
              </div>
            </div>
          </div>
        </section>

        {/* 5. MEET AUTOTELE — ISOMETRIC FLOATING ARCHITECTURE */}
        <section id="isometric" className="bg-transparent border-t border-white/[0.08] py-24 sm:py-32 px-5 sm:px-8">
          <div className="max-w-6xl mx-auto">
            <div className="text-center max-w-2xl mx-auto mb-14 space-y-3" data-reveal>
              <span className="font-mono text-[11px] tracking-[0.22em] text-[#767c89] uppercase">
                {t.isometric.eyebrow}
              </span>
              <h2 className={`font-heading text-3xl sm:text-5xl font-extrabold text-white ${isRtl ? 'leading-[1.3]' : 'leading-tight'}`}>
                {t.isometric.headline}
              </h2>
              <p className="text-xs sm:text-sm text-[#767c89]">{t.isometric.hint}</p>
            </div>

            <IsometricStack
              tiles={t.isometric.tiles}
              activeTileId={activeIsoTile}
              onSelectTile={setActiveIsoTile}
            />
          </div>
        </section>

        {/* 6. CORE MODULES — APPLE 3D VISUAL CARDS WITH 3D TILT */}
        <section className="bg-transparent border-t border-white/[0.08] py-24 sm:py-32 px-5 sm:px-8">
          <div className="max-w-6xl mx-auto">
            <div className="text-center max-w-2xl mx-auto mb-14 space-y-3" data-reveal>
              <span className="font-mono text-[11px] tracking-[0.22em] text-[#767c89] uppercase">
                {t.modules.eyebrow}
              </span>
              <h2 className={`font-heading text-3xl sm:text-5xl font-extrabold text-white ${isRtl ? 'leading-[1.3]' : 'leading-tight'}`}>
                {t.modules.headline}
              </h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5" data-reveal>
              {t.modules.items.map((mod) => (
                <TiltCard
                  key={mod.id}
                  className="arch-card rounded-[24px] p-6 sm:p-8 flex flex-col justify-between gap-6 group"
                >
                  {/* Bespoke Apple 3D Render Visual */}
                  <div className="relative h-56 sm:h-64 rounded-2xl overflow-hidden bg-[#060709] border border-white/[0.08] flex items-center justify-center">
                    <img
                      src={mod.image}
                      alt={mod.title}
                      className="w-full h-full object-cover apple-art-mask group-hover:scale-105 transition-transform duration-700 ease-out"
                    />
                    <span className="absolute top-3 left-3 font-mono text-[10px] tracking-widest uppercase px-2.5 py-1 rounded-full bg-black/60 backdrop-blur-md border border-white/15 text-[#b4b9c4]">
                      {mod.tag}
                    </span>
                  </div>

                  <div className="space-y-2">
                    <h3 className="font-heading text-xl font-bold text-white">{mod.title}</h3>
                    <p className="text-xs sm:text-sm text-[#9ca3af] leading-relaxed">{mod.desc}</p>
                  </div>
                </TiltCard>
              ))}
            </div>
          </div>
        </section>

        {/* 7. READY-TO-RUN WORKFLOWS (3x2 /001../006 ALL WITH 3D TILT) */}
        <section id="workflows" className="bg-transparent border-t border-white/[0.08] py-24 sm:py-32 px-5 sm:px-8">
          <div className="max-w-6xl mx-auto">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-6 mb-12" data-reveal>
              <div className="space-y-2 max-w-2xl">
                <span className="font-mono text-[11px] tracking-[0.22em] text-[#767c89] uppercase">
                  {t.workflows.eyebrow}
                </span>
                <h2 className="font-heading text-3xl sm:text-4xl font-extrabold text-white leading-tight">
                  {t.workflows.headline}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => goToApp('trial')}
                className="pill-glass px-5 py-2.5 text-xs font-mono cursor-pointer shrink-0 self-start sm:self-auto"
              >
                {t.workflows.ctaTop}
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5" data-reveal>
              {t.workflows.items.map((wf) => (
                <TiltCard
                  key={wf.code}
                  className="arch-card rounded-[22px] p-6 flex flex-col justify-between gap-6"
                >
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2.5">
                        <div className="w-8 h-8 rounded-xl bg-white/[0.06] border border-white/15 flex items-center justify-center text-white">
                          {renderWorkflowIcon(wf.icon)}
                        </div>
                        <span className="font-mono text-[11px] text-[#767c89]" dir="ltr">{wf.code}</span>
                      </div>
                      <span className="font-mono text-xs px-2.5 py-0.5 rounded-md bg-white/[0.06] border border-white/10 text-white" dir="ltr">
                        {wf.cmd}
                      </span>
                    </div>
                    <h3 className="font-heading text-lg font-bold text-white">{wf.title}</h3>
                    <p className="font-mono text-[11px] text-[#767c89] leading-relaxed">
                      {wf.flow}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => setSimWorkflow(wf)}
                    className="w-full py-2.5 rounded-xl border border-white/10 bg-white/[0.04] hover:bg-white/[0.1] text-xs font-mono text-[#f4f5f7] transition-colors cursor-pointer"
                  >
                    {t.workflows.useTemplate}
                  </button>
                </TiltCard>
              ))}
            </div>
          </div>
        </section>

        {/* 8. TRANSPARENT PRICING MATRIX (ALL WITH 3D TILT) */}
        <section id="pricing" className="bg-transparent border-t border-white/[0.08] py-24 sm:py-32 px-5 sm:px-8">
          <div className="max-w-6xl mx-auto">
            <div className="text-center max-w-2xl mx-auto mb-14 space-y-3" data-reveal>
              <span className="font-mono text-[11px] tracking-[0.22em] text-[#767c89] uppercase">
                {t.pricing.eyebrow}
              </span>
              <h2 className="font-heading text-3xl sm:text-5xl font-extrabold text-white">
                {t.pricing.headline}
              </h2>
              <p className="text-sm text-[#767c89]">{t.pricing.sub}</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 items-stretch" data-reveal>
              {t.pricing.plans.map((plan) => (
                <TiltCard
                  key={plan.id}
                  className={`arch-card rounded-[24px] p-6 flex flex-col justify-between ${
                    plan.featured ? 'border-white/40 ring-1 ring-white/25 bg-[#111319]' : ''
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-4">
                      <span className="font-mono text-[10px] tracking-widest text-[#767c89] uppercase">
                        {plan.code}
                      </span>
                      {plan.featured && (
                        <span className="w-2 h-2 rounded-full bg-white shadow-[0_0_12px_#fff]" />
                      )}
                    </div>

                    <h3 className="font-heading text-lg font-bold text-white mb-2">{plan.name}</h3>
                    <div className="flex items-baseline gap-2 mb-3">
                      <span className="font-heading text-4xl font-extrabold text-white tabular-nums" dir="ltr">
                        {plan.price}
                      </span>
                      <span className="text-xs text-[#767c89]">{plan.period}</span>
                    </div>

                    <p className="text-xs text-[#b4b9c4] leading-relaxed mb-6 min-h-[38px]">
                      {plan.desc}
                    </p>

                    <ul className="space-y-2.5 pt-4 border-t border-white/10 mb-7">
                      {plan.features.map((f) => (
                        <li key={f} className="flex items-start gap-2 text-xs text-[#b4b9c4]">
                          <Icons.Check className="w-3.5 h-3.5 text-white shrink-0 mt-0.5" />
                          <span>{f}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <button
                    type="button"
                    onClick={() => goToApp(plan.id)}
                    className={`w-full py-3 text-xs font-bold cursor-pointer ${
                      plan.featured ? 'pill-white' : 'pill-glass'
                    }`}
                  >
                    {plan.cta}
                  </button>
                </TiltCard>
              ))}
            </div>
          </div>
        </section>

        {/* 9. STICKY SPLIT FAQ ACCORDION (LIQUID GLASS CONTAINER) */}
        <section id="faq" className="bg-transparent border-t border-white/[0.08] py-24 sm:py-32 px-5 sm:px-8">
          <div className="max-w-6xl mx-auto rounded-[28px] liquid-glass p-7 sm:p-12 grid grid-cols-1 lg:grid-cols-12 gap-12 items-start">
            <div className="lg:col-span-5 lg:sticky lg:top-24 space-y-5">
              <span className="font-mono text-[11px] tracking-[0.22em] text-[#767c89] uppercase">
                {t.faq.eyebrow}
              </span>
              <h2 className={`font-heading text-3xl sm:text-5xl font-extrabold text-white ${isRtl ? 'leading-[1.34]' : 'leading-tight'}`}>
                {t.faq.headline}
              </h2>
              <button
                type="button"
                onClick={() => goToApp('trial')}
                className="pill-glass px-5 py-2.5 text-xs font-mono cursor-pointer"
              >
                {t.faq.cta}
              </button>
            </div>

            <div className="lg:col-span-7 divide-y divide-white/10 border-t border-b border-white/10">
              {t.faq.items.map((item, idx) => {
                const isOpen = openFaq === idx;
                return (
                  <div key={item.q}>
                    <button
                      type="button"
                      onClick={() => setOpenFaq(isOpen ? -1 : idx)}
                      className="w-full py-6 text-start flex items-center justify-between gap-4 cursor-pointer group"
                    >
                      <span className="font-heading text-base sm:text-lg font-semibold text-white group-hover:text-white/80 transition-colors">
                        {item.q}
                      </span>
                      <Icons.Plus
                        className={`w-4 h-4 text-[#767c89] shrink-0 transition-transform duration-300 ${
                          isOpen ? 'rotate-45 text-white' : ''
                        }`}
                      />
                    </button>
                    {isOpen && (
                      <div className="pb-6 text-xs sm:text-sm text-[#b4b9c4] leading-relaxed">
                        {item.a}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* 10. CLOSING OBSCURED MONOCHROME CTA */}
        <section className="relative overflow-hidden bg-transparent border-t border-white/[0.08] py-28 sm:py-36 px-5 sm:px-8 text-center">
          <video
            autoPlay
            loop
            muted
            playsInline
            className="absolute inset-0 w-full h-full object-cover opacity-15 pointer-events-none"
          >
            <source src="hero.mp4" type="video/mp4" />
          </video>
          <div className="absolute inset-0 bg-gradient-to-b from-[#07090d]/85 via-[#07090d]/60 to-[#07090d]/90 pointer-events-none" />

          <div className="relative z-10 max-w-2xl mx-auto rounded-[28px] liquid-glass p-8 sm:p-12 space-y-6" data-reveal>
            <span className="font-mono text-[11px] tracking-[0.22em] text-[#767c89] uppercase">
              {t.closing.eyebrow}
            </span>
            <h2 className="font-heading text-3xl sm:text-5xl font-extrabold text-white leading-tight">
              {t.closing.headline}
            </h2>
            <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => goToApp('trial')}
                className="pill-white px-7 py-3.5 text-sm cursor-pointer"
              >
                {t.closing.cta}
              </button>
              <button
                type="button"
                onClick={() => goToApp()}
                className="pill-glass px-6 py-3.5 text-sm cursor-pointer"
              >
                {t.closing.secondary}
              </button>
            </div>
          </div>
        </section>
      </main>

      {/* 11. Minimalist Liquid Glass Footer */}
      <footer className="relative z-10 border-t border-white/[0.12] liquid-glass-subtle py-12 px-5 sm:px-8">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-start md:items-center justify-between gap-8">
          <div className="space-y-2">
            <div className="flex items-center gap-2.5">
              <div className="w-6 h-6 rounded-full bg-white/10 p-1 flex items-center justify-center">
                <img src="logo.png" alt="AutoTele" className="w-full h-full object-contain" />
              </div>
              <span className="font-heading font-bold text-base text-white">AutoTele</span>
            </div>
            <p className="text-xs text-[#767c89] max-w-sm">{t.footer.tagline}</p>
          </div>

          <div className="flex flex-wrap items-center gap-6 text-xs text-[#b4b9c4]">
            <button type="button" onClick={() => scrollToSection('about')} className="hover:text-white cursor-pointer">{t.nav.about}</button>
            <button type="button" onClick={() => scrollToSection('old-way')} className="hover:text-white cursor-pointer">{t.nav.oldWay}</button>
            <button type="button" onClick={() => scrollToSection('workflows')} className="hover:text-white cursor-pointer">{t.nav.workflows}</button>
            <button type="button" onClick={() => scrollToSection('pricing')} className="hover:text-white cursor-pointer">{t.nav.pricing}</button>
            <a href="https://t.me/AutoTeleSupport" target="_blank" rel="noreferrer" className="hover:text-white">Telegram Support</a>
          </div>
        </div>
        <div className="max-w-6xl mx-auto mt-8 pt-6 border-t border-white/[0.06] flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] font-mono text-[#525763]">
          <span>© {new Date().getFullYear()} {t.footer.copyright}</span>
          <span>AR · EN · AWS CLOUD WORKERS</span>
        </div>
      </footer>

      {/* Modal 1: Live YouTube Walkthrough */}
      <ModalDialog
        open={demoModalOpen}
        onClose={() => setDemoModalOpen(false)}
        title={t.modal.demoTitle}
      >
        <div className="aspect-video rounded-xl overflow-hidden border border-white/10 bg-black">
          <iframe
            className="w-full h-full"
            src="https://www.youtube.com/embed/6AgFaRE3T8M?autoplay=1&rel=0"
            title="AutoTele Live Demo"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowFullScreen
          />
        </div>
      </ModalDialog>

      {/* Modal 2: Workflow Command Live Preview */}
      <ModalDialog
        open={Boolean(simWorkflow)}
        onClose={() => setSimWorkflow(null)}
        title={simWorkflow ? `${t.modal.simTitle} — ${simWorkflow.cmd}` : ''}
      >
        {simWorkflow && (
          <div className="space-y-5">
            <div className="rounded-xl border border-white/10 bg-[#060709] p-4 space-y-4">
              <div className="flex justify-start">
                <div className="rounded-xl bg-[#16181f] border border-white/10 px-4 py-3 text-xs sm:text-sm font-mono text-white whitespace-pre-line">
                  {simWorkflow.userMsg}
                </div>
              </div>
              <div className="flex justify-end">
                <div className="rounded-xl bg-[#57c1ff]/10 border border-[#57c1ff]/30 px-4 py-3 text-xs sm:text-sm text-[#f4f5f7] leading-relaxed">
                  <div className="font-mono text-[10px] text-[#57c1ff] mb-1">AutoTele Engine</div>
                  {simWorkflow.botReply}
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setSimWorkflow(null)}
                className="pill-glass px-5 py-2 text-xs cursor-pointer"
              >
                {t.modal.close}
              </button>
              <button
                type="button"
                onClick={() => goToApp('trial')}
                className="pill-white px-5 py-2 text-xs cursor-pointer"
              >
                {t.modal.tryNow}
              </button>
            </div>
          </div>
        )}
      </ModalDialog>
    </div>
  );
};

const rootEl = document.getElementById('landing-root');
if (rootEl) {
  ReactDOM.createRoot(rootEl).render(<AutoTeleAwwwardsLanding />);
}
