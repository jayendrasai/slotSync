import { Building2, Car, FileText, Landmark, Mail, Zap } from 'lucide-react';

export function DeptIcon({ name, className = 'h-6 w-6' }: { name: string; className?: string }) {
  switch (name) {
    case 'Car':
      return <Car className={className} aria-hidden="true" />;
    case 'Landmark':
      return <Landmark className={className} aria-hidden="true" />;
    case 'FileText':
      return <FileText className={className} aria-hidden="true" />;
    case 'Mail':
      return <Mail className={className} aria-hidden="true" />;
    case 'Zap':
      return <Zap className={className} aria-hidden="true" />;
    default:
      return <Building2 className={className} aria-hidden="true" />;
  }
}
