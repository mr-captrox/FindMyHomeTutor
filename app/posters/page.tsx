import { redirect } from 'next/navigation';

// Legacy route — all tutor traffic now goes to /tuitions
export default function PostersPage() {
  redirect('/tuitions');
}
