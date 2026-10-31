import { currentRole } from '@/lib/auth';
import Picker from '@/components/Picker';

// The role comes from the signed cookie, so this page is never prerendered or cached.
export const dynamic = 'force-dynamic';

export default async function Page() {
  return <Picker initialRole={await currentRole()} />;
}
