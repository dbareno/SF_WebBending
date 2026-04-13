import { motion, AnimatePresence } from 'framer-motion';
import { MoldsReviewContent } from './MoldsReviewContent';

export function MoldsReviewModal({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  if (!isOpen) return null;

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
        <motion.div 
          initial={{ opacity: 0, scale: 0.95, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 20 }}
          transition={{ duration: 0.2 }}
          className="w-full max-w-7xl overflow-hidden rounded-2xl flex flex-col max-h-[90vh]"
        >
          <MoldsReviewContent onClose={onClose} />
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
