from app.evaluators.equivalence import evaluate_result_equivalence
from app.evaluators.exact_match import evaluate_exact_match
from app.evaluators.hallucination import evaluate_hallucinations
from app.evaluators.schema_linking import evaluate_schema_linking
from app.evaluators.scorer import compute_overall_score
from app.evaluators.syntax import evaluate_syntax


def test_syntax_evaluator():
    assert evaluate_syntax("SELECT id, name FROM customers;").valid is True
    assert evaluate_syntax("SELECT FROM WHERE;").valid is False


def test_exact_match_evaluator():
    res = evaluate_exact_match(
        "select  name,  id  from  customers ",
        "SELECT name, id FROM customers;",
    )
    assert res.exact_match_string is True
    assert res.exact_match_ast is True

    diff_format = evaluate_exact_match(
        "SELECT name FROM customers WHERE id = 1",
        "SELECT name FROM customers WHERE id=1;",
    )
    assert diff_format.exact_match_ast is True


def test_equivalence_evaluator():
    # Unordered rows + numeric tolerance + NULL == NULL
    res = evaluate_result_equivalence(
        ["name", "total"],
        [["Bob", 200.00001], ["Alice", None]],
        ["total", "name"],
        [[None, "Alice"], [200.0, "Bob"]],
        column_order_sensitive=False,
        row_order_sensitive=False,
        null_equals_null=True,
        numeric_tolerance=1e-4,
    )
    assert res.is_match is True

    # Order sensitive failure
    ordered = evaluate_result_equivalence(
        ["name"], [["Bob"], ["Alice"]],
        ["name"], [["Alice"], ["Bob"]],
        row_order_sensitive=True,
    )
    assert ordered.is_match is False


def test_schema_linking_and_hallucination():
    linking = evaluate_schema_linking(
        "SELECT c.name FROM customers c JOIN orders o ON c.id = o.customer_id",
        "SELECT name FROM customers c JOIN orders o ON c.id = o.customer_id",
    )
    assert linking.f1 == 1.0

    catalog = {
        "customers": {"id", "name", "city"},
        "orders": {"id", "customer_id", "amount"},
    }
    clean = evaluate_hallucinations("SELECT c.name, o.amount FROM customers c JOIN orders o ON c.id = o.customer_id", catalog)
    assert clean.has_hallucination is False

    bad = evaluate_hallucinations("SELECT c.email FROM customers c JOIN invoices i ON c.id = i.cust_id", catalog)
    assert bad.has_hallucination is True
    assert "invoices" in bad.hallucinated_tables
    assert "customers.email" in bad.hallucinated_columns


def test_scorer():
    perfect = compute_overall_score(
        execution_accuracy=True,
        execution_success=True,
        syntax_valid=True,
        schema_linking_f1=1.0,
        exact_match_ast=True,
    )
    assert perfect.overall_score == 1.0

    partial = compute_overall_score(
        execution_accuracy=False,
        execution_success=True,
        syntax_valid=True,
        schema_linking_f1=0.5,
        exact_match_ast=False,
    )
    assert 0.0 < partial.overall_score < 1.0
