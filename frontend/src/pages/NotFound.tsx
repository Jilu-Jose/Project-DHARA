import { Link } from 'react-router-dom';
import { EmptyState } from '../components/ui';
export default function NotFound() {
  return <div className="container-x py-20"><EmptyState title="Page not found" action={<Link to="/" className="btn-primary">Go to home</Link>}>The page you were looking for does not exist.</EmptyState></div>;
}
