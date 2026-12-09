import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

import { PhotoUploadDropzone } from '@/components/upload/PhotoUploadDropzone';
import { DEFAULT_PREFERENCES, PreferencesForm } from '@/components/hairstyles/PreferencesForm';
import { BeforeAfterSlider } from '@/components/comparison/BeforeAfterSlider';
import { ImageComparisonModal } from '@/components/comparison/ImageComparisonModal';
import { Navbar } from '@/components/layout/Navbar';
import { BrandLogo } from '@/components/common/BrandLogo';
import { FaceShapeIllustration } from '@/components/common/FaceShapeIllustrations';
import { ConfirmationDialog } from '@/components/common/ConfirmationDialog';
import { AuthProvider } from '@/context/AuthContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import { StatusBadge, MockModeBanner, EmptyState } from '@/components/common/CommonUI';

function renderWithProviders(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter>{ui}</MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe('StyleMorph AI Premium Frontend Component Suite', () => {
  it('renders PhotoUploadDropzone with example portrait guidelines, consent, and format validation', () => {
    const onSelect = vi.fn();
    const onConsent = vi.fn();

    render(
      <PhotoUploadDropzone
        file={null}
        previewUrl={null}
        consentConfirmed={false}
        onConsentChange={onConsent}
        onFileSelect={onSelect}
      />
    );

    expect(screen.getByText(/Drag & drop your portrait photo here/i)).toBeInTheDocument();
    expect(screen.getByText(/Photo Quality Guidelines/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('checkbox'));
    expect(onConsent).toHaveBeenCalledWith(true);

    const input = screen.getByLabelText(/Upload portrait photograph/i);
    const badFile = new File(['hello'], 'doc.pdf', { type: 'application/pdf' });
    fireEvent.change(input, { target: { files: [badFile] } });
    expect(screen.getByRole('alert')).toHaveTextContent(/Unsupported format/i);
    expect(onSelect).not.toHaveBeenCalled();

    const goodFile = new File([new Uint8Array([0xff, 0xd8, 0xff])], 'portrait.jpg', { type: 'image/jpeg' });
    fireEvent.change(input, { target: { files: [goodFile] } });
    expect(onSelect).toHaveBeenCalledWith(goodFile);
  });

  it('renders PreferencesForm with recommendation count cards, Skip — Let AI Decide, and submit', () => {
    const onChange = vi.fn();
    const onCountChange = vi.fn();
    const onSubmit = vi.fn();
    const onSkip = vi.fn();

    render(
      <PreferencesForm
        value={DEFAULT_PREFERENCES}
        onChange={onChange}
        recommendationCount={2}
        onRecommendationCountChange={onCountChange}
        onSubmit={onSubmit}
        onSkip={onSkip}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: /Skip — Let AI Decide/i }));
    expect(onSkip).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /^Masculine$/i }));
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ hairstyle_category: 'Masculine styles' }));

    fireEvent.click(screen.getByRole('button', { name: /3 Styles/i }));
    expect(onCountChange).toHaveBeenCalledWith(3);

    fireEvent.click(screen.getByRole('button', { name: /Generate My New Look/i }));
    expect(onSubmit).toHaveBeenCalledWith(DEFAULT_PREFERENCES);
  });

  it('supports keyboard accessibility, zoom controls, and comparison modal on BeforeAfterSlider', () => {
    const onClose = vi.fn();
    render(
      <ImageComparisonModal
        open={true}
        originalUrl="/assets/demo/hero-original.jpg"
        generatedUrl="/assets/demo/hero-textured-crop.jpg"
        hairstyleName="Textured Crop"
        onClose={onClose}
      />
    );

    expect(screen.getByText(/Before \(Original\)/i)).toBeInTheDocument();
    expect(screen.getByText(/After \(Textured Crop\)/i)).toBeInTheDocument();

    const slider = screen.getByRole('slider');
    expect(slider).toHaveAttribute('aria-valuenow', '50');
    fireEvent.keyDown(slider, { key: 'ArrowRight' });
    expect(slider).toHaveAttribute('aria-valuenow', '55');
    fireEvent.keyDown(slider, { key: 'ArrowLeft' });
    expect(slider).toHaveAttribute('aria-valuenow', '50');

    fireEvent.click(screen.getByLabelText(/Zoom in/i));
    expect(screen.getByText('125%')).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText(/Close comparison modal/i));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('renders floating translucent Navbar with branding, navigation links, and mobile menu toggle', () => {
    renderWithProviders(<Navbar />);
    expect(screen.getByText(/StyleMorph/i)).toBeInTheDocument();
    expect(screen.getByText(/Explore Styles/i)).toBeInTheDocument();
    expect(screen.getByText(/Virtual Try-On/i)).toBeInTheDocument();

    const menuBtn = screen.getByLabelText(/Toggle navigation menu/i);
    expect(menuBtn).toHaveAttribute('aria-expanded', 'false');
    fireEvent.click(menuBtn);
    expect(menuBtn).toHaveAttribute('aria-expanded', 'true');
  });

  it('renders BrandLogo, FaceShapeIllustration, ConfirmationDialog, and shared status UI', () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    render(
      <div>
        <BrandLogo showTagline />
        <FaceShapeIllustration shape="Oval" />
        <StatusBadge status="COMPLETED" />
        <MockModeBanner isMock={true} />
        <EmptyState icon={<span>★</span>} title="No sessions" description="Upload a photo to begin." />
        <ConfirmationDialog
          open={true}
          title="Delete Session?"
          description="Confirm permanent erasure."
          confirmLabel="Delete"
          destructive
          onConfirm={onConfirm}
          onCancel={onCancel}
        />
      </div>
    );

    expect(screen.getByText(/Your Hair\. Your Style\. Reimagined by AI\./i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Oval face shape diagram/i)).toBeInTheDocument();
    expect(screen.getByText('Completed')).toBeInTheDocument();
    expect(screen.getByText(/Development Mock Mode Active/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /^Delete$/i }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it('renders standalone BeforeAfterSlider cleanly', () => {
    render(
      <BeforeAfterSlider
        originalUrl="/orig.jpg"
        generatedUrl="/gen.jpg"
        hairstyleName="Modern Quiff"
      />
    );
    expect(screen.getByText(/Before & After: Modern Quiff/i)).toBeInTheDocument();
  });
});
