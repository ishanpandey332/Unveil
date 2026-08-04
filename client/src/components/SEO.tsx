import { Helmet } from "react-helmet-async";

interface SEOProps {
    title: string;
    description: string;
}

export default function SEO({ title, description }: SEOProps) {
    return (
        <Helmet>
            <title>{title}</title>

            <meta name="description" content={description} />

            <meta
                name="keywords"
                content="AI Detector, AI Content Detector, Fake News Detection, AI Text Detector, AI Image Detector, Unveil"
            />

            <meta name="author" content="Unveil" />

            <meta property="og:title" content={title} />

            <meta property="og:description" content={description} />

            <meta property="og:type" content="website" />
        </Helmet>
    );
}