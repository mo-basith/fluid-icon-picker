'use client';

import { useState } from 'react';
import type { Role } from '@/lib/types';
import Lock from './Lock';
import AppView from './AppView';

export default function Picker({ initialRole }: { initialRole: Role | null }) {
  const [role, setRole] = useState<Role | null>(initialRole);
  if (!role) return <Lock onUnlock={setRole} />;
  return <AppView role={role} onLocked={() => setRole(null)} />;
}
