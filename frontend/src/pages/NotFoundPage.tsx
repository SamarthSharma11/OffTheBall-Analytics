import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';

export function NotFoundPage() {
  return (
    <div className="landing-page" style={{ display: 'grid', placeItems: 'center', padding: 32, textAlign: 'center' }}>
      <div>
        <span className="eyebrow">
          <span className="eyebrow-dot" /> 404
        </span>
        <h1 style={{ fontFamily: 'Space Grotesk', fontSize: 54, margin: '14px 0' }}>Offside — Route Not Found</h1>
        <p style={{ color: '#9ea79d', marginBottom: 28 }}>
          The requested player, match, or page does not exist.
        </p>
        <Link to="/" className="button-primary">
          <ArrowLeft size={15} /> Back to Home
        </Link>
      </div>
    </div>
  );
}
