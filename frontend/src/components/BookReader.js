import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import { Button } from './ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Switch } from './ui/switch';
import { toast } from 'sonner';
import { 
  BookOpen, 
  ChevronLeft, 
  ChevronRight, 
  ArrowLeft, 
  Sparkles,
  Eye,
  FileText,
  Loader2
} from 'lucide-react';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const axiosInstance = axios.create({
  baseURL: API,
  withCredentials: true,
});

const BookReader = ({ user }) => {
  const { bookId } = useParams();
  const navigate = useNavigate();
  
  const [book, setBook] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [pageContent, setPageContent] = useState(null);
  const [progress, setProgress] = useState(null);
  const [loading, setLoading] = useState(true);
  const [simplifying, setSimplifying] = useState(false);
  const [showSimplified, setShowSimplified] = useState(false);

  useEffect(() => {
    fetchBookDetails();
    fetchProgress();
  }, [bookId]);

  useEffect(() => {
    if (book && currentPage) {
      fetchPageContent(currentPage);
      updateProgress(currentPage);
    }
  }, [currentPage, book]);

  const fetchBookDetails = async () => {
    try {
      const response = await axiosInstance.get(`/books/${bookId}`);
      setBook(response.data);
    } catch (error) {
      toast.error('Failed to fetch book details');
      navigate('/dashboard');
    }
  };

  const fetchProgress = async () => {
    try {
      const response = await axiosInstance.get(`/books/${bookId}/progress`);
      setProgress(response.data);
      setCurrentPage(response.data.last_page);
    } catch (error) {
      // If no progress found, start at page 1
      setCurrentPage(1);
    } finally {
      setLoading(false);
    }
  };

  const fetchPageContent = async (pageNumber) => {
    try {
      const response = await axiosInstance.get(`/books/${bookId}/pages/${pageNumber}`);
      setPageContent(response.data);
      setShowSimplified(!!response.data.simplified_text);
    } catch (error) {
      toast.error('Failed to fetch page content');
    }
  };

  const updateProgress = async (pageNumber) => {
    try {
      await axiosInstance.put(`/books/${bookId}/progress?page_number=${pageNumber}`);
    } catch (error) {
      // Silent fail for progress updates
    }
  };

  const handleSimplifyPage = async () => {
    if (!pageContent) return;

    setSimplifying(true);
    try {
      const response = await axiosInstance.post(`/books/${bookId}/pages/${currentPage}/simplify`);
      setPageContent({
        ...pageContent,
        simplified_text: response.data.simplified_text
      });
      setShowSimplified(true);
      toast.success('Page simplified successfully!');
    } catch (error) {
      toast.error('Failed to simplify page');
    } finally {
      setSimplifying(false);
    }
  };

  const goToPage = (pageNumber) => {
    if (pageNumber >= 1 && pageNumber <= book.total_pages) {
      setCurrentPage(pageNumber);
    }
  };

  const goToPreviousPage = () => {
    if (currentPage > 1) {
      setCurrentPage(currentPage - 1);
    }
  };

  const goToNextPage = () => {
    if (currentPage < book.total_pages) {
      setCurrentPage(currentPage + 1);
    }
  };

  const calculateProgress = () => {
    if (!book) return 0;
    return Math.round((currentPage / book.total_pages) * 100);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 flex items-center justify-center">
        <div className="loading-spinner"></div>
      </div>
    );
  }

  if (!book) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 flex items-center justify-center">
        <div className="text-center">
          <h2 className="text-xl text-slate-600">Book not found</h2>
          <Button onClick={() => navigate('/dashboard')} className="mt-4">
            Back to Dashboard
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-blue-50">
      {/* Header */}
      <header className="bg-white/70 backdrop-blur-md shadow-sm border-b border-slate-200/50 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => navigate('/dashboard')}
                className="mr-4"
              >
                <ArrowLeft className="h-4 w-4 mr-1" />
                Back
              </Button>
              
              <div className="flex items-center">
                <div className="p-2 bg-blue-100 rounded-lg mr-3">
                  <BookOpen className="h-5 w-5 text-blue-600" />
                </div>
                <div>
                  <h1 className="font-semibold text-slate-900 truncate max-w-xs">
                    {book.title}
                  </h1>
                  <p className="text-sm text-slate-500">
                    Page {currentPage} of {book.total_pages}
                  </p>
                </div>
              </div>
            </div>

            <div className="flex items-center space-x-4">
              <div className="text-sm text-slate-600">
                {calculateProgress()}% complete
              </div>
              <div className="progress-bar w-24">
                <div 
                  className="progress-fill" 
                  style={{ width: `${calculateProgress()}%` }}
                ></div>
              </div>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Page Navigation */}
        <Card className="page-nav mb-6 fade-in">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <Button
                variant="outline"
                onClick={goToPreviousPage}
                disabled={currentPage === 1}
                className="flex items-center"
              >
                <ChevronLeft className="h-4 w-4 mr-1" />
                Previous
              </Button>

              <div className="flex items-center space-x-4">
                <span className="text-sm text-slate-600">Page</span>
                <input
                  type="number"
                  min="1"
                  max={book.total_pages}
                  value={currentPage}
                  onChange={(e) => goToPage(parseInt(e.target.value) || 1)}
                  className="w-16 px-2 py-1 text-center border border-slate-300 rounded"
                />
                <span className="text-sm text-slate-600">of {book.total_pages}</span>
              </div>

              <Button
                variant="outline"
                onClick={goToNextPage}
                disabled={currentPage === book.total_pages}
                className="flex items-center"
              >
                Next
                <ChevronRight className="h-4 w-4 ml-1" />
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Simplification Controls */}
        <Card className="mb-6 fade-in">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-4">
                <Button
                  onClick={handleSimplifyPage}
                  disabled={simplifying || !pageContent}
                  className="bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700 transition-all duration-300"
                >
                  {simplifying ? (
                    <>
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                      Simplifying...
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-4 w-4 mr-2" />
                      Simplify this page
                    </>
                  )}
                </Button>

                {pageContent?.simplified_text && (
                  <div className="flex items-center space-x-2">
                    <span className="text-sm text-slate-600">
                      {showSimplified ? 'Simplified' : 'Original'}
                    </span>
                    <Switch
                      checked={showSimplified}
                      onCheckedChange={setShowSimplified}
                    />
                    <div className="flex items-center text-sm text-slate-500">
                      {showSimplified ? (
                        <Eye className="h-4 w-4 mr-1" />
                      ) : (
                        <FileText className="h-4 w-4 mr-1" />
                      )}
                      {showSimplified ? 'Simplified View' : 'Original View'}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Page Content */}
        <Card className="page-content slide-up">
          <CardHeader>
            <CardTitle className="flex items-center text-lg">
              <FileText className="h-5 w-5 mr-2" />
              Page {currentPage}
              {showSimplified && pageContent?.simplified_text && (
                <span className="ml-2 px-2 py-1 bg-purple-100 text-purple-700 text-xs rounded-full">
                  Simplified
                </span>
              )}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {pageContent ? (
              <div className="prose prose-slate max-w-none">
                <div className="whitespace-pre-wrap leading-relaxed text-slate-700">
                  {showSimplified && pageContent.simplified_text
                    ? pageContent.simplified_text
                    : pageContent.original_text}
                </div>
              </div>
            ) : (
              <div className="flex items-center justify-center py-12">
                <div className="loading-spinner"></div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Page Navigation Footer */}
        <div className="flex justify-center mt-8">
          <div className="flex items-center space-x-2">
            <Button
              variant="outline"
              size="sm"
              onClick={goToPreviousPage}
              disabled={currentPage === 1}
            >
              <ChevronLeft className="h-4 w-4" />
            </Button>
            
            <span className="px-4 py-2 text-sm text-slate-600">
              {currentPage} / {book.total_pages}
            </span>
            
            <Button
              variant="outline"
              size="sm"
              onClick={goToNextPage}
              disabled={currentPage === book.total_pages}
            >
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </main>
    </div>
  );
};

export default BookReader;