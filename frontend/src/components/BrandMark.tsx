export function BrandMark({ light = false }: { light?: boolean }) {
  return (
    <div className="brand-mark" aria-label="OffTheBall">
      <span className={light ? 'brand-dot brand-dot-light' : 'brand-dot'} />
      <span className={light ? 'brand-name brand-name-light' : 'brand-name'}>OffTheBall</span>
    </div>
  );
}
