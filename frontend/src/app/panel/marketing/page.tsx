import { redirect } from 'next/navigation';

// Marketing analytics now lives in /panel/growth tabs (bookmarks keep working).
export default function Page() {
  redirect('/panel/growth?tab=funnels');
}
