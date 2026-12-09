import { create } from 'zustand';

type StudentUiState = {
  buddyOpen: boolean;
  buddyCode?: string;
  notificationsOpen: boolean;
  openBuddy: (code?: string) => void;
  setBuddyOpen: (open: boolean) => void;
  setNotificationsOpen: (open: boolean) => void;
};

export const useStudentUi = create<StudentUiState>((set) => ({
  buddyOpen: false,
  buddyCode: undefined,
  notificationsOpen: false,
  openBuddy: (code) => set({ buddyOpen: true, buddyCode: code }),
  setBuddyOpen: (open) => set({ buddyOpen: open, ...(open ? {} : { buddyCode: undefined }) }),
  setNotificationsOpen: (open) => set({ notificationsOpen: open }),
}));
