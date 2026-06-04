export default function HeaderWordmark() {
  return (
    <div className="flex min-w-0 items-center gap-2.5" aria-label="EulerFlow">
      <div className="flex items-center gap-1.5 sm:gap-2" aria-hidden="true">
        <WordmarkLetters letters={['E', 'U', 'L']} />
        <PolarisStar />
        <WordmarkLetters letters={['E', 'R', 'F', 'L', 'O', 'W']} />
      </div>
      <span className="hidden rounded-full border border-[#d8d0c4] bg-white/50 px-2 py-0.5 text-[11px] text-[#7d746a] lg:inline">
        Scientific Research OS
      </span>
    </div>
  );
}

function WordmarkLetters({ letters }: { letters: string[] }) {
  return (
    <span className="flex items-center gap-1.5 font-serif text-[1rem] font-medium leading-none text-[var(--euler-blue)] sm:gap-2 sm:text-[1.08rem]">
      {letters.map((letter, index) => (
        <span key={`${letter}-${index}`} className="block">
          {letter}
        </span>
      ))}
    </span>
  );
}

function PolarisStar() {
  return (
    <svg
      className="h-5 w-5 flex-shrink-0 sm:h-6 sm:w-6"
      viewBox="-24 -24 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path d="M0 -23L3.2 -3.2L22 0L3.2 3.2L0 23L-3.2 3.2L-22 0L-3.2 -3.2L0 -23Z" fill="#405B68" />
      <path d="M0 -14.5L1.9 -1.9L14.5 0L1.9 1.9L0 14.5L-1.9 1.9L-14.5 0L-1.9 -1.9L0 -14.5Z" fill="#D9C7A7" />
      <path
        d="M0 -18V18M-18 0H18M-12.8 -12.8L12.8 12.8M12.8 -12.8L-12.8 12.8"
        stroke="#405B68"
        strokeWidth="0.7"
        strokeLinecap="round"
        opacity="0.34"
      />
      <path d="M0 -6.5L1 -1L6.5 0L1 1L0 6.5L-1 1L-6.5 0L-1 -1L0 -6.5Z" fill="#FFF7D6" />
    </svg>
  );
}
